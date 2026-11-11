# Repository and Unit of Work

## What it is

The **Repository** pattern abstracts data access behind a collection-like interface (`IOrderRepository` with `Add`/`GetById`/`Remove`), and the **Unit of Work** pattern coordinates saving multiple changes as one atomic transaction. They're classic, valuable patterns — but with EF Core there's a crucial twist: **`DbContext` is already a Unit of Work, and `DbSet<T>` is already a repository** ([Ch19 §01](../19-EFCore/01-DbContext.md)). So the central question isn't "how do I implement these patterns?" but "do I need *another* abstraction on top of EF Core's, and if so, why?" Adding repositories reflexively over EF Core is one of the most common over-engineering mistakes.

```csharp
// DbContext IS a Unit of Work; DbSet IS a repository:
public class AppDbContext : DbContext {
    public DbSet<Order> Orders => Set<Order>();      // a repository of Orders
}
// Tracks changes across many entities, then commits them atomically:
order.Ship();
customer.Promote();
await db.SaveChangesAsync();   // ← Unit of Work: one transaction for all tracked changes
```

## Why it exists

Repository and Unit of Work were invented to separate domain logic from data access and to group changes into one transaction. With EF Core, `DbSet<T>` already **is** a repository and `DbContext` already **is** a unit of work, so wrapping them again is often pure ceremony. Knowing *when* an extra abstraction pays off (aggregate-focused repositories, multiple stores, testability seams) and when it just hides EF Core's power is a key senior judgment call.

---

## What the patterns are

- **Repository** — mediates between the domain and data mapping, exposing a **collection-like** interface for an aggregate ([16-DomainPersistence.md](16-DomainPersistence.md)): `Add`, `GetById`, `Remove`, query methods. The domain depends on the *interface*; the implementation handles storage.
- **Unit of Work** — tracks changes made during a business operation and commits them as **one atomic transaction** (all-or-nothing), so partial updates don't corrupt state.

These let the domain be persistence-ignorant ([16-DomainPersistence.md](16-DomainPersistence.md)) and changes be transactional.

---

## EF Core already implements both

The key realization: EF Core's `DbContext` **is** a Unit of Work (it tracks changes across entities and commits them atomically on `SaveChanges`), and each `DbSet<T>` **is** a repository (a queryable collection you `Add`/`Remove`/`Find` on). So wrapping EF Core in a *generic* repository/UoW often **adds a layer that duplicates what EF Core already provides** — with downsides:

```csharp
// ✗ A generic repository over EF Core — usually redundant, and it leaks/limits EF Core:
public class Repository<T> where T : class {
    public Task<T?> GetByIdAsync(int id) => _db.Set<T>().FindAsync(id).AsTask();
    public IQueryable<T> Query() => _db.Set<T>();    // leaks IQueryable anyway — abstraction is thin
    // ...wraps Add/Remove/SaveChanges that DbContext already exposes
}
```

A generic repo tends to either **leak `IQueryable`** (so it's not really abstracting anything) or **hide EF Core's power** (Include, projections, AsNoTracking, split queries — [Ch19 §09](../19-EFCore/09-Performance.md)) behind a lowest-common-denominator interface that forces inefficient access. Either way, it's often ceremony without benefit.

---

## When a repository *is* worth it

Repositories aren't useless — they're valuable when they earn their keep:

- **A domain-meaningful interface for an aggregate** — not a generic `Repository<T>`, but `IOrderRepository` with **intention-revealing** methods (`GetPendingOrdersForCustomer`, `Add`) that express how the domain accesses *that* aggregate ([16-DomainPersistence.md](16-DomainPersistence.md)). This abstracts persistence behind the domain's language, encapsulates query complexity, and keeps the domain testable.
- **Decoupling the domain from EF Core** — if you want the domain/application to not reference EF Core at all (Clean architecture — [15-SolutionLayout.md](15-SolutionLayout.md)), a repository interface in the domain (implemented in infrastructure) provides that seam.
- **Encapsulating complex/repeated queries** — a place to put a non-trivial query so it's defined once and named.
- **Testability** — a focused repository interface is easy to fake in unit tests ([Ch31 §03](../31-Testing/03-Mocking.md)) (though integration tests against a real DB via Testcontainers are often better for data logic — [Ch31 §08](../31-Testing/08-TestContainers.md)).

The rule of thumb: a **specific, domain-oriented repository per aggregate** can be worthwhile; a **generic `Repository<T>` that just wraps `DbSet<T>`** usually isn't.

---

## When to skip it

For many apps — especially CRUD-style ([18-CQRS.md](18-CQRS.md)) — using `DbContext`/`DbSet` **directly** (or via CQRS query/command handlers that use EF Core directly) is simpler and more powerful than adding a repository layer. You keep EF Core's full querying capability, write less code, and avoid an abstraction that adds nothing. Modern guidance (including from the EF Core team) is that **EF Core already provides Repository/UoW**, so add another layer only for a concrete reason (domain decoupling, intention-revealing aggregate access), not by default.

---

## Transactions beyond one SaveChanges

`SaveChanges` is atomic for one call. When a business operation spans **multiple** `SaveChanges` or external systems, use an explicit **transaction** ([Ch19 §08](../19-EFCore/08-Transactions.md)) or, for cross-service consistency, the **outbox pattern** ([Ch24 §07](../24-Messaging/07-Patterns.md), [19-DomainEvents.md](19-DomainEvents.md)). Don't conflate "Unit of Work" with "I need a repository wrapper" — EF Core's transaction support covers the multi-step case directly.

---

## An aggregate repository that earns its keep

```csharp
public interface IOrderRepository                       // in Domain/Application: expressed in domain terms
{
    Task<Order?> GetAsync(OrderId id, CancellationToken ct);
    void Add(Order order);
}

internal sealed class OrderRepository(ShopDbContext db) : IOrderRepository   // in Infrastructure
{
    public Task<Order?> GetAsync(OrderId id, CancellationToken ct) =>
        db.Orders.Include(o => o.Lines).SingleOrDefaultAsync(o => o.Id == id, ct);   // always loads the WHOLE aggregate
    public void Add(Order order) => db.Orders.Add(order);
}
```

It's narrow (no `IQueryable` leaking out, no generic `GetAll`), it loads complete aggregates, and the unit of work stays the `DbContext` (`SaveChangesAsync` called once per use case, usually by the handler or a pipeline behavior).

## Transactions that span more than one `SaveChanges`

```csharp
var strategy = db.Database.CreateExecutionStrategy();           // required when retry-on-failure is enabled
await strategy.ExecuteAsync(async () =>
{
    await using var tx = await db.Database.BeginTransactionAsync(ct);
    // ... several SaveChangesAsync calls, raw SQL, or ExecuteUpdateAsync ...
    await db.SaveChangesAsync(ct);
    await db.Orders.Where(o => o.Expired).ExecuteDeleteAsync(ct);
    await tx.CommitAsync(ct);
});
```

When SQL Server's `EnableRetryOnFailure` (or another retrying strategy) is on, user-initiated transactions must run **inside the execution strategy**. Otherwise EF Core throws, because it can't safely retry half a transaction ([19-EFCore/08-Transactions.md](../19-EFCore/08-Transactions.md)).

## Testing without a repository layer

The usual argument for a repository is testability, but EF Core is testable directly. Use **SQLite in-memory** or **Testcontainers** for realistic tests, and unit-test the domain model without any data access at all ([19-EFCore/14-Testing.md](../19-EFCore/14-Testing.md)). Mocking a generic repository mostly tests your mocks.

---

## Common bugs
### Generic `Repository<T>` over EF Core by default

It usually duplicates `DbSet<T>`, leaks `IQueryable` (no real abstraction), or hides EF Core's power (Include/projections/AsNoTracking). Add a repository only for a **specific, domain-oriented** reason — not reflexively.

### A UoW wrapper around DbContext

`DbContext` *is* the Unit of Work. Wrapping `SaveChanges` in an `IUnitOfWork.Commit()` adds indirection for no gain. Use `SaveChanges`/transactions directly.

### Repository methods that return `IQueryable`

If the repository returns `IQueryable`, callers compose queries on it — so it isn't abstracting persistence at all. Either fully encapsulate queries (return materialized results / domain objects) or skip the repository.

### Hiding performance features

A repository that only exposes `GetAll`/`GetById` forces loading whole entities, blocking projections, `AsNoTracking`, and split queries ([Ch19 §09](../19-EFCore/09-Performance.md)). Don't let the abstraction cause N+1/over-fetching.

### Over-abstracting a CRUD app

For simple CRUD, direct `DbContext`/`DbSet` (or CQRS handlers using EF Core) is simpler and better than a repository layer. Match the abstraction to the need.

---

## Performance notes

A generic repository returning `IEnumerable<T>` (instead of letting queries compose) silently pulls whole tables into memory. If you abstract, keep query composition in the database, or expose purpose-built query methods. Use `AsNoTracking` and projections for reads.

## When to use / when to avoid

- **Use** narrow, aggregate-oriented repositories in DDD-style codebases, or when the persistence technology really varies (EF Core plus a document store).
- **Avoid** generic `IRepository<T>` wrappers over EF Core and "UnitOfWork" classes that just forward to `SaveChanges`.

---

## Summary

- **Repository** abstracts data access behind a collection-like interface; **Unit of Work** commits multiple changes atomically — but **EF Core's `DbContext` is already a Unit of Work and `DbSet<T>` is already a repository** ([Ch19 §01](../19-EFCore/01-DbContext.md)).
- A **generic `Repository<T>` over EF Core** is usually over-engineering — it duplicates `DbSet`, **leaks `IQueryable`** (no real abstraction), or **hides EF Core's power** (Include/projections/AsNoTracking — [Ch19 §09](../19-EFCore/09-Performance.md)).
- A repository **is** worth it as a **specific, domain-oriented interface per aggregate** (`IOrderRepository` with intention-revealing methods) — to decouple the domain from EF Core ([15-SolutionLayout.md](15-SolutionLayout.md)), encapsulate complex queries, and aid testing — not as a reflexive generic wrapper.
- For **CRUD/simple apps**, use `DbContext`/`DbSet` (or CQRS handlers) directly; for multi-step/cross-service atomicity use explicit **transactions** ([Ch19 §08](../19-EFCore/08-Transactions.md)) or the **outbox** ([Ch24 §07](../24-Messaging/07-Patterns.md)) — not a UoW wrapper.

→ Next: [18-CQRS.md](18-CQRS.md)
