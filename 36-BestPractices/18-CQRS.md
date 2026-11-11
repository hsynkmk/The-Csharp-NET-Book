# CQRS

## What it is

**CQRS** (Command Query Responsibility Segregation) is the principle that **commands** (operations that *change* state) and **queries** (operations that *read* state) are different responsibilities and can be modeled, optimized, and even stored separately. Instead of one model/service doing both, you have **command handlers** (perform an action, enforce business rules — [16-DomainPersistence.md](16-DomainPersistence.md)) and **query handlers** (return data shaped for a view, often bypassing the domain model). It ranges from a lightweight code organization (separate handlers, same database) to a full architecture (separate read/write *stores*). The art is applying the **right amount** — CQRS is frequently **overkill**.

```csharp
// Command — changes state, returns nothing meaningful (or an id/result):
public record PlaceOrderCommand(int CustomerId, List<LineDto> Lines) : IRequest<int>;
public class PlaceOrderHandler(AppDbContext db) : IRequestHandler<PlaceOrderCommand, int> {
    public async Task<int> Handle(PlaceOrderCommand cmd, CancellationToken ct) {
        var order = Order.Place(cmd.CustomerId, cmd.Lines);   // domain enforces rules
        db.Orders.Add(order);
        await db.SaveChangesAsync(ct);
        return order.Id;
    }
}

// Query — returns a read-shaped DTO, can bypass the domain and project directly:
public record GetOrderSummary(int OrderId) : IRequest<OrderSummaryDto>;
public class GetOrderSummaryHandler(AppDbContext db) : IRequestHandler<GetOrderSummary, OrderSummaryDto> {
    public Task<OrderSummaryDto> Handle(GetOrderSummary q, CancellationToken ct) =>
        db.Orders.Where(o => o.Id == q.OrderId)
                 .Select(o => new OrderSummaryDto(o.Id, o.Total, o.Status))   // project for the view
                 .FirstAsync(ct);
}
```

## Why it exists

Reads and writes have different needs. Writes enforce invariants on rich aggregates inside transactions. Reads want fast, denormalized shapes for screens and APIs, often across aggregates. Forcing both through the same model makes reads slow (loading aggregates to show a list) and writes cluttered (models bent around UI needs). **CQRS** separates them so each side can be optimized for its job, from simply having separate handler classes all the way to separate read stores.

---

## Why separate reads and writes

Reads and writes have genuinely different needs:

| | Commands (writes) | Queries (reads) |
|---|---|---|
| Goal | enforce business rules, change state | return data fast, shaped for a view |
| Model | **rich domain model**, aggregates ([02](16-DomainPersistence.md)) | flat **DTOs/projections**, no domain |
| Concerns | validation, invariants, transactions | performance, denormalization, paging |
| Frequency | fewer | usually **many more** |

Forcing both through one model causes friction: the rich domain model (great for protecting write invariants) is awkward and slow for reads (you load whole aggregates to display two fields). CQRS lets **writes** go through the domain (rules enforced) and **reads** **project directly** to view-shaped DTOs ([Ch19 §09](../19-EFCore/09-Performance.md)) — each optimized for its job. This separation is the core benefit even in its lightweight form.

---

## The mediator pattern (MediatR)

CQRS is commonly implemented with a **mediator** (the popular library is **MediatR**): controllers/endpoints send a **request** (command or query) and a mediator routes it to the matching **handler** — decoupling the caller from the handler:

```csharp
// Endpoint just sends the request — doesn't know the handler:
app.MapPost("/orders", async (PlaceOrderCommand cmd, ISender mediator) =>
    Results.Ok(await mediator.Send(cmd)));
```

Benefits: thin controllers ([24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md) warns against fat ones), one handler per use case (single responsibility — [Ch36 SOLID](README.md)), and **pipeline behaviors** — cross-cutting concerns (validation, logging, transactions, caching) wrapped around every handler in one place:

```csharp
// A validation behavior runs for every request, before its handler:
public class ValidationBehavior<TReq, TRes> : IPipelineBehavior<TReq, TRes> { /* validate, then next() */ }
```

> **Note**: MediatR became commercially licensed in recent versions; alternatives (or hand-rolled dispatch) exist. The **pattern** (request → handler, pipeline behaviors) is what matters, not the specific library.

---

## The spectrum: lightweight to full CQRS

CQRS isn't all-or-nothing — it's a spectrum:

1. **Lightweight (most common, recommended default when CQRS fits)** — separate command/query **handlers**, **same database**, reads project directly to DTOs while writes go through the domain. Simple, big readability win, no extra infrastructure.
2. **Separate read models** — a denormalized read store/views updated from the write side (often via domain events — [19-DomainEvents.md](19-DomainEvents.md)) for read performance at scale.
3. **Full CQRS with separate stores + event sourcing** — distinct write store (events) and read store (projections), eventually consistent. Powerful but **complex** (eventual consistency, projections, replay) — justified only for specific high-scale/audit needs.

Most teams should use **level 1**; escalate only when read/write scaling or modeling pressure demands it. Jumping to full CQRS+event sourcing for a normal app is a classic over-engineering trap.

---

## When CQRS is overkill

CQRS adds indirection (more types: commands, queries, handlers). For a **simple CRUD app** with no meaningful difference between read and write models, it's ceremony — direct controllers + EF Core ([17-RepositoryUnitOfWork.md](17-RepositoryUnitOfWork.md)) are simpler and clearer. CQRS earns its keep when:

- Read and write models genuinely **diverge** (complex domain writes, very different read shapes).
- You want **uniform cross-cutting handling** (validation/logging/transactions via pipeline behaviors).
- Reads need **independent optimization/scaling** from writes.

If none of those apply, skip it. "CQRS everywhere" produces a maze of handlers for trivial operations.

---

## CQRS without a library

You don't need MediatR (now commercially licensed) to get the pattern. A few interfaces and DI are enough:

```csharp
public interface ICommandHandler<in TCommand> { Task HandleAsync(TCommand command, CancellationToken ct); }
public interface IQueryHandler<in TQuery, TResult> { Task<TResult> HandleAsync(TQuery query, CancellationToken ct); }

public sealed record PlaceOrder(CustomerId Customer, IReadOnlyList<LineDto> Lines);

internal sealed class PlaceOrderHandler(IOrderRepository orders, ShopDbContext db) : ICommandHandler<PlaceOrder>
{
    public async Task HandleAsync(PlaceOrder cmd, CancellationToken ct)
    {
        var order = new Order(new OrderId(Guid.NewGuid()), cmd.Customer);
        foreach (var l in cmd.Lines) order.AddLine(l.Product, l.Quantity, l.UnitPrice);
        order.Submit();
        orders.Add(order);
        await db.SaveChangesAsync(ct);
    }
}

// Read side: no aggregate, no tracking — project straight to the DTO the screen needs
public sealed record OrderSummary(Guid Id, string Customer, decimal Total, string Status);
internal sealed class GetOrdersHandler(ShopDbContext db) : IQueryHandler<GetOrders, IReadOnlyList<OrderSummary>>
{
    public async Task<IReadOnlyList<OrderSummary>> HandleAsync(GetOrders q, CancellationToken ct) =>
        await db.Orders.AsNoTracking()
            .Where(o => o.CustomerId == q.Customer)
            .Select(o => new OrderSummary(o.Id.Value, o.Customer.Name, o.Lines.Sum(l => l.UnitPrice.Amount * l.Quantity), o.Status.ToString()))
            .ToListAsync(ct);
}

// Registration (Scrutor or a reflection scan can automate this)
builder.Services.AddScoped<ICommandHandler<PlaceOrder>, PlaceOrderHandler>();
app.MapPost("/orders", (PlaceOrder cmd, ICommandHandler<PlaceOrder> h, CancellationToken ct) => h.HandleAsync(cmd, ct));
```

**Pipeline behaviors** (logging, validation, transactions) become **decorators** around the handler interfaces ([17-HostingDIConfig/06-Decorate.md](../17-HostingDIConfig/06-Decorate.md)). Alternatives to MediatR include source-generated mediators (for example the `Mediator` package), Wolverine, or plain handlers called directly from endpoints.

## Eventual consistency on the read side

With a **separate read store** (a denormalized table, a document database, a search index), the read model is updated **after** the write commits, usually from domain or integration events and an outbox ([19-DomainEvents.md](19-DomainEvents.md)). Users may briefly see stale data. Design the UI for it: return the new ID or state from the command, or show "processing…" states.

---

## Common bugs
### Full CQRS + event sourcing by default

Separate stores and event sourcing bring eventual consistency, projections, and replay complexity that most apps don't need. Start **lightweight** (handlers + one database); escalate only for concrete scaling/audit needs.

### CQRS on a simple CRUD app

Commands/queries/handlers for trivial create-read-update-delete is needless ceremony. Use direct controllers + EF Core when read and write models don't diverge.

### Fat handlers / leaking the domain into queries

Queries should **project to DTOs** (bypass the domain for reads); commands go through the domain. Loading full aggregates for reads (or putting business logic in queries) loses the benefit.

### Coupling to a specific mediator library

The value is the **pattern** (request→handler, pipeline behaviors), not MediatR specifically (now licensed). Keep handlers framework-light so the dispatch mechanism is swappable.

### Pipeline behaviors hiding too much

Cross-cutting behaviors (validation, transactions) are powerful but can obscure control flow if overused. Keep them focused and few.

---

## Performance notes

The read side gets most of the wins: projections, `AsNoTracking`, Dapper for hot queries, caching and read replicas. The write side stays transactional and correct. A separate read store scales reads independently, at the cost of a sync pipeline and eventual consistency.

## When to use / when to avoid

- **Use** command/query handler separation freely: it's cheap and clarifies code. Use separate read models or stores when read and write loads or shapes diverge strongly.
- **Avoid** full CQRS with event sourcing and separate databases for simple CRUD. The operational cost is large and the benefit is negligible.

---

## Summary

- **CQRS** separates **commands** (change state, go through the **rich domain** + enforce rules) from **queries** (read, **project directly to view-shaped DTOs**, bypass the domain) — each optimized for its different needs.
- It's commonly implemented with a **mediator** (MediatR-style: request → handler) giving **thin controllers**, one handler per use case, and **pipeline behaviors** for cross-cutting concerns (validation/logging/transactions) — though the *pattern* matters more than the (now-licensed) library.
- It's a **spectrum**: **lightweight** (separate handlers, one DB — the recommended default when CQRS fits) → separate **read models** → full **CQRS + event sourcing** (separate stores, eventual consistency — complex, only for high-scale/audit needs).
- CQRS is **overkill** for simple CRUD where read/write models don't diverge — use direct controllers + EF Core instead; adopt CQRS when models diverge, you want uniform cross-cutting handling, or reads need independent scaling.

→ Next: [19-DomainEvents.md](19-DomainEvents.md)
