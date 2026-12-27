# Domain Events

## What it is

A **domain event** records that **something meaningful happened in the domain** — "an order was placed," "a payment failed," "a user registered." Instead of an aggregate ([16-DomainPersistence.md](16-DomainPersistence.md)) directly calling all the things that should react (send an email, update inventory, notify shipping), it **raises an event**, and separate **handlers** react. This decouples the core business action from its side effects: the `Order` aggregate doesn't need to know about email or inventory — it just declares "I was placed," and interested handlers respond. The result is cohesive aggregates, single-responsibility handlers, and an extensible system (add a reaction without touching the aggregate).

```csharp
public class Order {
    private readonly List<IDomainEvent> _events = new();
    public IReadOnlyList<IDomainEvent> DomainEvents => _events;

    public static Order Place(int customerId, IEnumerable<LineDto> lines) {
        var order = new Order(customerId, lines);        // the constructor sets Id (a Guid): see the note below
        order._events.Add(new OrderPlaced(order.Id, customerId, order.Total));   // record what happened
        return order;
    }
}
public record OrderPlaced(Guid OrderId, int CustomerId, decimal Total) : IDomainEvent;
```

The ID must exist **before** saving. With an `int` that the database generates, `order.Id` is still `0` when the event is recorded, and every handler gets `0`. Create the ID in code instead, for example with `Guid.CreateVersion7()`.

## Why it exists

When an order is placed, many things should happen: reserve stock, send a confirmation, update loyalty points, notify the warehouse. Calling all of them from the `PlaceOrder` method couples the core use case to every reaction and makes it fragile. **Domain events** record "this happened" inside the domain, and **handlers** react separately. That gives you open/closed extension of behavior, clearer aggregates, and a natural bridge to integration messages for other services.

---

## Raising and dispatching

The aggregate **records** events as part of its behavior (it doesn't dispatch them itself — that would re-couple it). The events are **dispatched after the changes are persisted**, typically by the infrastructure (e.g., overriding `SaveChanges` to collect and publish events from tracked entities — [Ch19 §11](../19-EFCore/11-Interceptors.md)):

```csharp
// In the DbContext / a SaveChanges interceptor: after saving, dispatch collected events
public override async Task<int> SaveChangesAsync(CancellationToken ct = default) {
    var result = await base.SaveChangesAsync(ct);
    var events = ChangeTracker.Entries<IHasDomainEvents>()
        .SelectMany(e => e.Entity.DomainEvents).ToList();
    foreach (var e in events) await _dispatcher.DispatchAsync(e, ct);   // handlers react
    return result;
}
```

Handlers (one per concern) react:

```csharp
public class SendConfirmationOnOrderPlaced : IDomainEventHandler<OrderPlaced> {
    public Task Handle(OrderPlaced e, CancellationToken ct) => _email.SendConfirmationAsync(e.OrderId, ct);
}
public class ReserveInventoryOnOrderPlaced : IDomainEventHandler<OrderPlaced> { /* ... */ }
```

Each handler does **one** thing; adding a new reaction means adding a handler, not editing `Order` (Open/Closed — [Ch36 SOLID](README.md)).

---

## Domain events vs integration events

A critical distinction:

| | Domain event | Integration event |
|---|---|---|
| Scope | **inside** one service/process | **across** services/boundaries |
| Delivery | in-process (same transaction context) | via a message broker ([Ch24](../24-Messaging/README.md)) |
| Consistency | with the aggregate's transaction | eventual, network |
| Example | `OrderPlaced` → reserve inventory (same app) | `OrderPlaced` → notify the shipping *service* |

- **Domain events** are **in-process** — handled within the same service, often within or right after the same transaction, to coordinate side effects in *this* application.
- **Integration events** cross **service boundaries** — published to a broker (RabbitMQ/Service Bus/Kafka — [Ch24](../24-Messaging/README.md), [Ch35 §04/§08](../35-Azure/04-ServiceBus.md)) for *other* services to consume, with eventual consistency.

Don't conflate them: a domain event might *cause* an integration event to be published (often via the outbox — below), but they operate at different scopes with different delivery/consistency guarantees.

---

## The timing problem and the outbox pattern

A subtle hazard: if you dispatch events that have **external side effects** (send an email, publish an integration event) *before* the transaction commits, and the commit then fails, you've fired side effects for something that didn't happen. Conversely, if you publish an integration event *after* commit but the broker call fails, you've committed locally but lost the event — an **inconsistency** between your database and downstream services (the **dual-write problem**).

The **outbox pattern** solves this for integration events ([Ch24 §07](../24-Messaging/07-Patterns.md)):

```
1. In the SAME transaction as the business change, write the integration event to an "outbox" table.
   (DB change + outbox row commit atomically — no dual-write.)
2. A separate process reads the outbox and publishes to the broker, marking rows sent.
   (At-least-once delivery; consumers are idempotent — [Ch07 §07].)
```

This guarantees that an event is published **if and only if** the business change was committed — atomically tying the local state change to the eventual message. It's the standard way to bridge a domain change to a reliable integration event without the dual-write race. (Pure in-process domain-event handlers that only touch the same database can run in the same transaction and don't need the outbox; it's the **external** publish that does.)

---

## Collecting events in entities and dispatching them on save

```csharp
public abstract class Entity
{
    private readonly List<IDomainEvent> _events = [];
    public IReadOnlyList<IDomainEvent> DomainEvents => _events;
    protected void Raise(IDomainEvent e) => _events.Add(e);
    public void ClearDomainEvents() => _events.Clear();
}

public sealed record OrderSubmitted(OrderId OrderId, CustomerId Customer) : IDomainEvent;
// inside Order.Submit():  Raise(new OrderSubmitted(Id, CustomerId));

// Dispatch from an EF Core interceptor so EVERY SaveChanges publishes the events
public sealed class DomainEventsInterceptor(IServiceProvider sp) : SaveChangesInterceptor
{
    public override async ValueTask<InterceptionResult<int>> SavingChangesAsync(
        DbContextEventData data, InterceptionResult<int> result, CancellationToken ct = default)
    {
        var entities = data.Context!.ChangeTracker.Entries<Entity>().Select(e => e.Entity)
                           .Where(e => e.DomainEvents.Count > 0).ToList();
        var events = entities.SelectMany(e => e.DomainEvents).ToList();
        entities.ForEach(e => e.ClearDomainEvents());

        foreach (var ev in events)                         // handlers run BEFORE commit, in the same transaction
        {
            var handlerType = typeof(IDomainEventHandler<>).MakeGenericType(ev.GetType());
            foreach (dynamic h in sp.GetServices(handlerType))
                await h.HandleAsync((dynamic)ev, ct);
        }
        return await base.SavingChangesAsync(data, result, ct);
    }
}
```

**Before or after commit?**
- **Before commit**: handlers' changes join the same transaction, so everything succeeds or fails together. This suits in-process consistency (for example updating another aggregate's counter).
- **After commit**: suits side effects outside the database (emails, HTTP calls, messages). But if the process crashes between the commit and the handler, the side effect is **lost**, which is why you need the **outbox**.

The `dynamic` dispatch keeps the sample short. Real code uses a small generic wrapper or a source-generated dispatcher to avoid `dynamic` (and to stay AOT-friendly).

## The outbox, concretely

```csharp
// In the same transaction as the business change: store the integration message as a row
db.OutboxMessages.Add(new OutboxMessage(Guid.NewGuid(), "OrderSubmitted",
    JsonSerializer.Serialize(new OrderSubmittedV1(order.Id.Value)), DateTime.UtcNow));
await db.SaveChangesAsync(ct);
// A BackgroundService polls unsent rows, publishes them to the broker, then marks them sent.
```

The message is published **at least once**, so consumers must be idempotent. MassTransit, NServiceBus and Wolverine ship transactional outboxes so you don't have to hand-roll one ([24-Messaging/07-Patterns.md](../24-Messaging/07-Patterns.md)).

---

## Common bugs
### Aggregate dispatching its own events (re-coupling)

If the aggregate calls handlers directly, it's coupled to them again — defeating the point. The aggregate **records** events; infrastructure **dispatches** them (after save).

### Side effects before commit

Dispatching events with external effects before the transaction commits means a failed commit leaves side effects for an event that "didn't happen." Dispatch after a successful save (and use the outbox for cross-service publishes).

### Dual-write (DB then broker) without an outbox

Committing the DB then publishing to a broker can lose the message if the publish fails — DB and downstream diverge. Use the **outbox** ([Ch24 §07](../24-Messaging/07-Patterns.md)) to publish atomically with the DB change.

### Conflating domain and integration events

In-process domain events ≠ cross-service integration events (different scope/delivery/consistency). Keep them distinct; a domain event may trigger an integration event (via outbox), but they're not the same thing.

### Non-idempotent integration handlers

Outbox/broker delivery is at-least-once — consumers can see an event more than once. Make integration-event handlers **idempotent** ([Ch24 §07](../24-Messaging/07-Patterns.md)).

---

## Performance notes

In-transaction handlers lengthen the transaction, so keep them quick and database-local. Push slow work (I/O, external calls) to after-commit processing through the outbox, which also takes it off the request's latency path.

## When to use / when to avoid

- **Use** domain events when one business occurrence triggers several independent reactions, or when other services must learn about it (through integration events and an outbox).
- **Avoid** them as a hidden control-flow mechanism for logic that must run synchronously and in order. An explicit method call is clearer there.

---

## Summary

- **Domain events** record that *something meaningful happened* so an aggregate ([16-DomainPersistence.md](16-DomainPersistence.md)) doesn't directly call its side effects — the aggregate **records** events; **handlers** (one per concern, single-responsibility) **react**, making the system decoupled and extensible (add a reaction without editing the aggregate).
- The aggregate doesn't dispatch its own events; **infrastructure dispatches them after persistence** (e.g., a `SaveChanges` interceptor collecting events from tracked entities — [Ch19 §11](../19-EFCore/11-Interceptors.md)).
- Distinguish **domain events** (in-process, this service, often same transaction) from **integration events** (cross-service, via a **broker** — [Ch24](../24-Messaging/README.md), eventual consistency); a domain event may *cause* an integration event.
- For cross-service publishing, use the **outbox pattern** — write the event to an outbox table **in the same transaction** as the business change, then a separate process publishes it — solving the **dual-write** problem (publish iff committed); keep integration handlers **idempotent**.

→ Next: [20-VerticalSlices.md](20-VerticalSlices.md)
