# Chapter 36 — Best Practices, Idioms & Architecture — Coding Problems

Theme: take bad code, make it good. Each problem presents an anti-pattern; refactor to idiomatic C# 14.

---

## Problem 1: Fix sync-over-async

```csharp
public class DataLoader {
    public Data Load(int id) {
        return _repo.GetAsync(id).Result;   // deadlock risk, blocks a thread
    }
}
```

<details><summary>Solution</summary>

```csharp
public class DataLoader {
    public Task<Data> LoadAsync(int id) => _repo.GetAsync(id);   // async all the way; pass-through
}
```

Make the method async (and rename with `Async`). It just forwards, so return the task directly — no state machine needed. If callers were also blocking, propagate async up the chain. Never `.Result`.

</details>

---

## Problem 2: Fix exception swallowing and stack-trace loss

```csharp
public void Process(string file) {
    try {
        var data = File.ReadAllText(file);
        Save(data);
    } catch (Exception ex) {
        Console.WriteLine("error");
        throw ex;                            // resets stack trace
    }
}
```

<details><summary>Solution</summary>

```csharp
public void Process(string file) {
    try {
        var data = File.ReadAllText(file);
        Save(data);
    } catch (IOException ex) {
        _logger.LogError(ex, "Failed to read {File}", file);   // log with context
        throw;                                                  // preserve original stack
    }
}
```

Catch the **specific** exception you can reason about, log it with context, and `throw;` (not `throw ex;`) to preserve the stack. Don't swallow with an empty/generic catch. Use a real logger, not `Console`.

</details>

---

## Problem 3: Eliminate primitive obsession

```csharp
public void Transfer(string from, string to, decimal amount, string currency) {
    // from/to are both strings — easy to swap by mistake
}
Transfer(toAccount, fromAccount, 100m, "USD");   // bug: arguments transposed, compiles fine
```

<details><summary>Solution</summary>

```csharp
public readonly record struct AccountId(string Value);
public readonly record struct Money(decimal Amount, string Currency) {
    public decimal Amount { get; init; } =
        Amount >= 0 ? Amount : throw new ArgumentOutOfRangeException(nameof(Amount));
}

public void Transfer(AccountId from, AccountId to, Money amount) { ... }

Transfer(new AccountId("ACC2"), new AccountId("ACC1"), new Money(100m, "USD"));
```

Value objects give type safety (can't pass `Money` where `AccountId` is expected) and centralize validation. `from`/`to` are still both `AccountId` (transposition possible) but currency/amount can no longer be mixed with account ids, and validation lives in `Money`.

</details>

---

## Problem 4: Refactor an anemic model

```csharp
public class ShoppingCart {
    public List<CartItem> Items { get; set; } = new();
    public decimal Total { get; set; }
}
public class CartService {
    public void AddItem(ShoppingCart cart, CartItem item) {
        cart.Items.Add(item);
        cart.Total += item.Price;   // can drift out of sync; anyone can set Total directly
    }
}
```

<details><summary>Solution</summary>

```csharp
public class ShoppingCart {
    private readonly List<CartItem> _items = new();
    public IReadOnlyList<CartItem> Items => _items;       // read-only view
    public decimal Total => _items.Sum(i => i.Price);     // computed — always consistent

    public void AddItem(CartItem item) {                   // behavior + invariant on the entity
        ArgumentNullException.ThrowIfNull(item);
        if (_items.Count >= 100) throw new InvalidOperationException("Cart full");
        _items.Add(item);
    }
    public void RemoveItem(CartItem item) => _items.Remove(item);
}
```

Behavior and invariants move onto the entity. `Total` is computed (can't drift). `Items` is a read-only view (callers can't bypass `AddItem`). The separate service is no longer needed for this logic.

</details>

---

## Problem 5: Replace service locator with DI

```csharp
public class OrderProcessor {
    public void Process(Order order) {
        var repo = ServiceLocator.Get<IOrderRepository>();
        var email = ServiceLocator.Get<IEmailSender>();
        repo.Save(order);
        email.Send(order.Email, "Confirmed");
    }
}
```

<details><summary>Solution</summary>

```csharp
public class OrderProcessor(IOrderRepository repo, IEmailSender email) {
    public void Process(Order order) {
        ArgumentNullException.ThrowIfNull(order);
        repo.Save(order);
        email.Send(order.Email, "Confirmed");
    }
}

// Registration
services.AddScoped<IOrderRepository, SqlOrderRepository>();
services.AddScoped<IEmailSender, SmtpEmailSender>();
services.AddScoped<OrderProcessor>();
```

Constructor injection (C# 12 primary constructor) makes dependencies explicit and testable — you can see what `OrderProcessor` needs from its signature, and mock both in tests. The hidden global locator is gone.

</details>

---

## Problem 6: Fix collection API design

```csharp
public class Team {
    public List<Player> Players = new();          // public mutable field exposing internals
    public List<Player> GetActivePlayers() {
        var active = Players.Where(p => p.IsActive).ToList();
        return active.Count > 0 ? active : null;   // returns null
    }
}
```

<details><summary>Solution</summary>

```csharp
public class Team {
    private readonly List<Player> _players = new();
    public IReadOnlyList<Player> Players => _players;     // read-only view, not the raw list

    public void AddPlayer(Player p) {                      // controlled mutation
        ArgumentNullException.ThrowIfNull(p);
        _players.Add(p);
    }

    public IReadOnlyList<Player> GetActivePlayers() =>
        _players.Where(p => p.IsActive).ToArray();         // never null — empty if none
}
```

Fixes: encapsulate the field, expose `IReadOnlyList<T>`, add controlled mutation, and return empty (`ToArray()`) instead of null. Now callers can't `Team.Players.Clear()` or hit a `NullReferenceException`.

</details>

---

## Problem 7: Replace magic strings/numbers

```csharp
public decimal CalculateShipping(string method, decimal weight) {
    if (method == "express") return weight * 5;
    if (method == "standard") return weight * 2;
    if (method == "free") return 0;
    throw new Exception("unknown");
}
```

<details><summary>Solution</summary>

```csharp
public enum ShippingMethod { Standard, Express, Free }

private const decimal ExpressRate = 5m;
private const decimal StandardRate = 2m;

public decimal CalculateShipping(ShippingMethod method, decimal weight) {
    ArgumentOutOfRangeException.ThrowIfNegative(weight);
    return method switch {
        ShippingMethod.Express  => weight * ExpressRate,
        ShippingMethod.Standard => weight * StandardRate,
        ShippingMethod.Free     => 0m,
        _ => throw new ArgumentOutOfRangeException(nameof(method)),
    };
}
```

Enum replaces magic strings (compile-checked, IntelliSense); named constants replace magic numbers; switch expression is exhaustive; specific exception. Typos like `"expres"` are now impossible.

</details>

---

## Problem 8: Add guard clauses with modern helpers

```csharp
public Order Create(Customer customer, string description, int quantity, decimal price) {
    if (customer == null) throw new ArgumentNullException("customer");
    if (description == null || description.Trim() == "")
        throw new ArgumentException("description required");
    if (quantity <= 0) throw new ArgumentException("quantity must be positive");
    // ... nested logic
}
```

<details><summary>Solution</summary>

```csharp
public Order Create(Customer customer, string description, int quantity, decimal price) {
    ArgumentNullException.ThrowIfNull(customer);
    ArgumentException.ThrowIfNullOrWhiteSpace(description);
    ArgumentOutOfRangeException.ThrowIfNegativeOrZero(quantity);
    ArgumentOutOfRangeException.ThrowIfNegative(price);

    // main logic at the top level — preconditions guaranteed
    return new Order(customer, description, quantity, price);
}
```

The modern helpers are concise, auto-fill the parameter name (via `CallerArgumentExpression`), and produce clear messages. Guard clauses keep the body flat.

</details>

---

## Problem 9: Make a type immutable

```csharp
public class Reservation {
    public int Id { get; set; }
    public DateTime Date { get; set; }
    public List<string> Guests { get; set; } = new();
}
// Anyone can mutate any field after creation, including the Guests list.
```

<details><summary>Solution</summary>

```csharp
public record Reservation {
    public required int Id { get; init; }
    public required DateTime Date { get; init; }
    public ImmutableArray<string> Guests { get; init; } = [];   // truly immutable member
}

var r = new Reservation { Id = 1, Date = date, Guests = ["Alice", "Bob"] };
var updated = r with { Date = newDate };   // non-destructive update; r unchanged
```

`init`-only + `required` makes fields immutable-after-construction and mandatory. Crucially, `Guests` is `ImmutableArray<string>` — using `List<string>` would be **shallow immutability** (callers could mutate the list). `with` enables non-destructive updates.

</details>

---

## Problem 10: The grand refactor

Modernize this 2015-era code to idiomatic C# 14, applying every relevant best practice.

```csharp
public class UserManager {
    public static UserManager Instance = new UserManager();
    private List<User> users = new List<User>();

    public List<User> GetUsers(string status) {
        List<User> result = new List<User>();
        for (int i = 0; i < users.Count; i++) {
            if (users[i].Status == status) {
                result.Add(users[i]);
            }
        }
        if (result.Count == 0) return null;
        return result;
    }

    public void AddUser(User u) {
        try {
            users.Add(u);
            EmailService.GetInstance().Send(u.Email, "Welcome");
        } catch (Exception ex) {
            throw ex;
        }
    }
}
```

<details><summary>Solution</summary>

```csharp
public enum UserStatus { Active, Suspended, Pending }

public record User {
    public required int Id { get; init; }
    public required string Email { get; init; }
    public UserStatus Status { get; init; } = UserStatus.Pending;
}

public class UserManager(IEmailSender email, ILogger<UserManager> logger) {
    private readonly List<User> _users = [];

    public IReadOnlyList<User> Users => _users;

    public IReadOnlyList<User> GetUsers(UserStatus status) =>
        _users.Where(u => u.Status == status).ToArray();   // LINQ, empty not null, enum not string

    public void AddUser(User user) {
        ArgumentNullException.ThrowIfNull(user);
        try {
            _users.Add(user);
            email.Send(user.Email, "Welcome");
        } catch (EmailException ex) {
            logger.LogError(ex, "Failed to send welcome email to {Email}", user.Email);
            throw;   // preserve stack; caller decides
        }
    }
}

// Registration (no singleton field, no service locator)
services.AddSingleton<UserManager>();
services.AddSingleton<IEmailSender, SmtpEmailSender>();
```

Changes applied:
- **Singleton field + service locator** → DI (constructor injection).
- **Magic string status** → `UserStatus` enum.
- **Mutable public state** (`Instance`, `users`) → encapsulated `_users`, read-only `Users` view.
- **Manual loop** → LINQ `Where`.
- **Returns null** → returns empty (`ToArray()`).
- **`throw ex;`** → `throw;` (preserve stack) + specific catch + structured logging.
- **Mutable `User`** → immutable `record` with `required`/`init`.
- **Field naming** → `_users`; collection expression `[]`.
- **Guard clause** → `ArgumentNullException.ThrowIfNull`.

</details>

---

This is the culmination: recognizing anti-patterns and reflexively refactoring to idiomatic, safe, modern C#. Once these refactors feel automatic, you've internalized the craft — beginner to expert, complete.

---

## Problem 11: Apply Open/Closed — kill the growing switch

This method must be edited for every new discount type. Refactor so new types require no edits to existing code.

```csharp
public decimal ApplyDiscount(Order o, string discountType) {
    switch (discountType) {
        case "percentage": return o.Total * 0.9m;
        case "fixed": return o.Total - 10m;
        case "none": return o.Total;
        default: throw new ArgumentException("unknown");
    }
}
```

<details><summary>Solution</summary>

```csharp
public interface IDiscount { decimal Apply(decimal total); }

public sealed class PercentageDiscount(decimal percent) : IDiscount {
    public decimal Apply(decimal total) => total * (1 - percent);
}
public sealed class FixedDiscount(decimal amount) : IDiscount {
    public decimal Apply(decimal total) => Math.Max(0, total - amount);
}
public sealed class NoDiscount : IDiscount {
    public decimal Apply(decimal total) => total;
}

public decimal ApplyDiscount(Order o, IDiscount discount) => discount.Apply(o.Total);
// New discount type = new class implementing IDiscount. ApplyDiscount never changes.
```

Open for extension (add a class), closed for modification (existing code untouched). Note: if the set of discounts is genuinely small and stable, a `switch` expression is also acceptable — apply OCP where variation is real.

</details>

---

## Problem 12: Decorator for cross-cutting concerns

Add caching and logging to an `IProductRepository` without modifying the SQL implementation.

<details><summary>Solution</summary>

```csharp
public interface IProductRepository { Product? Get(int id); }

public sealed class SqlProductRepository : IProductRepository {
    public Product? Get(int id) => /* hit the database */;
}

public sealed class CachingProductRepository(IProductRepository inner, IMemoryCache cache)
    : IProductRepository {
    public Product? Get(int id) => cache.GetOrCreate(id, _ => inner.Get(id));
}

public sealed class LoggingProductRepository(IProductRepository inner, ILogger<IProductRepository> log)
    : IProductRepository {
    public Product? Get(int id) {
        log.LogDebug("Fetching product {Id}", id);
        return inner.Get(id);
    }
}

// Compose: log every call, cache misses hit SQL
IProductRepository repo =
    new LoggingProductRepository(
        new CachingProductRepository(
            new SqlProductRepository(), cache), logger);
```

Each decorator adds one concern (SRP) without touching the others. Order matters: this logs every call and caches around SQL. Swap the order to log only cache misses.

</details>

---

## Problem 13: Replace exception-as-control-flow with a result type

This login uses exceptions for the (very common) failure case. Refactor.

```csharp
public User Login(string username, string password) {
    var user = _repo.Find(username);
    if (user == null) throw new Exception("User not found");
    if (!user.CheckPassword(password)) throw new Exception("Wrong password");
    return user;
}
// Caller:
try { var u = Login(name, pwd); ... } catch (Exception ex) { ShowError(ex.Message); }
```

<details><summary>Solution</summary>

```csharp
public readonly record struct Result<T>(bool Success, T? Value, string? Error) {
    public static Result<T> Ok(T value) => new(true, value, null);
    public static Result<T> Fail(string error) => new(false, default, error);
}

public Result<User> Login(string username, string password) {
    var user = _repo.Find(username);
    if (user is null) return Result<User>.Fail("Invalid credentials");
    if (!user.CheckPassword(password)) return Result<User>.Fail("Invalid credentials");
    return Result<User>.Ok(user);
}

// Caller — no try/catch for an expected outcome
var result = Login(name, pwd);
if (!result.Success) { ShowError(result.Error!); return; }
UseUser(result.Value!);
```

Login failure is **expected**, not exceptional — a result type makes it part of the signature, is far cheaper than throwing, and forces the caller to handle it. (Note: returning a generic "Invalid credentials" avoids leaking whether the username exists — a security best practice.)

</details>

---

## Problem 14: Fix broken equality

This type is used as a dictionary key but lookups fail. Find and fix the bug.

```csharp
public class Coordinate {
    public int Lat { get; set; }
    public int Lng { get; set; }
    public override bool Equals(object? o) => o is Coordinate c && c.Lat == Lat && c.Lng == Lng;
}

var map = new Dictionary<Coordinate, string>();
map[new Coordinate { Lat = 1, Lng = 2 }] = "home";
var found = map[new Coordinate { Lat = 1, Lng = 2 }];   // KeyNotFoundException!
```

<details><summary>Solution</summary>

Two bugs: (1) `GetHashCode` isn't overridden (so equal coordinates hash differently → different buckets → lookup misses); (2) mutable properties on a hash key are dangerous. Fix both — easiest is a `record struct`:

```csharp
public readonly record struct Coordinate(int Lat, int Lng);
// Synthesizes consistent Equals + GetHashCode + IEquatable; immutable.

var map = new Dictionary<Coordinate, string> {
    [new Coordinate(1, 2)] = "home"
};
var found = map[new Coordinate(1, 2)];   // "home" ✓
```

If a class is required, hand-write it correctly:

```csharp
public sealed class Coordinate(int lat, int lng) : IEquatable<Coordinate> {
    public int Lat { get; } = lat;   // immutable
    public int Lng { get; } = lng;
    public bool Equals(Coordinate? o) => o is not null && o.Lat == Lat && o.Lng == Lng;
    public override bool Equals(object? o) => Equals(o as Coordinate);
    public override int GetHashCode() => HashCode.Combine(Lat, Lng);   // consistent with Equals
}
```

The original overrode `Equals` without `GetHashCode` (the compiler warns CS0659) and used mutable properties — the two classic equality bugs.

</details>

---

## Problem 15: Refactor a service-locator class to constructor injection

```csharp
public class InvoiceService {
    public void Generate(int orderId) {
        var orders = ServiceLocator.Resolve<IOrderRepository>();
        var pdf = ServiceLocator.Resolve<IPdfGenerator>();
        var order = orders.Get(orderId);
        pdf.Create(order);
    }
}
```

<details><summary>Solution</summary>

```csharp
public class InvoiceService(IOrderRepository orders, IPdfGenerator pdf) {
    public void Generate(int orderId) {
        var order = orders.Get(orderId)
            ?? throw new InvalidOperationException($"Order {orderId} not found");
        pdf.Create(order);
    }
}

// Composition root
services.AddScoped<IOrderRepository, SqlOrderRepository>();
services.AddScoped<IPdfGenerator, PdfGenerator>();
services.AddScoped<InvoiceService>();
```

Dependencies are now explicit in the constructor (you can see what `InvoiceService` needs from its signature), the hidden global locator is gone, and it's trivially testable — inject mocks for `IOrderRepository`/`IPdfGenerator`. This is DIP + DI applied. See [12-DependencyInjection.md](12-DependencyInjection.md).

</details>

---

## Architecture & patterns at scale

---

## Problem 16: Refactor an anemic model to a rich one

```csharp
public class Order {
    public List<OrderLine> Lines { get; set; } = new();
    public OrderStatus Status { get; set; }
    public decimal Total { get; set; }
}
// elsewhere: order.Status = OrderStatus.Shipped; order.Total = order.Lines.Sum(...);
```

Make it protect its invariants.

<details>
<summary>Solution</summary>

```csharp
public class Order {
    private readonly List<OrderLine> _lines = new();
    public IReadOnlyList<OrderLine> Lines => _lines;
    public OrderStatus Status { get; private set; } = OrderStatus.Draft;
    public decimal Total => _lines.Sum(l => l.Subtotal);   // computed — can't drift

    public void AddLine(Product p, int qty) {
        if (Status != OrderStatus.Draft) throw new InvalidOperationException("Order already placed.");
        _lines.Add(new OrderLine(p, qty));
    }
    public void Ship() {
        if (Status != OrderStatus.Paid) throw new InvalidOperationException("Only paid orders ship.");
        Status = OrderStatus.Shipped;
    }
}
```

Encapsulated collection, private setters, state changes via methods that enforce rules — invalid states are unreachable ([16-DomainPersistence.md](16-DomainPersistence.md)).
</details>

---

## Problem 17: Replace Service Locator with constructor injection

```csharp
public class OrderService {
    public OrderService(IServiceProvider sp) => _sp = sp;
    public async Task ProcessAsync(int id) {
        var repo = _sp.GetService<IOrderRepository>();
        var email = _sp.GetService<IEmailSender>();
        // ...
    }
}
```

<details>
<summary>Solution</summary>

```csharp
public class OrderService(IOrderRepository repo, IEmailSender email) {
    public async Task ProcessAsync(int id) {
        var order = await repo.GetAsync(id);
        // ... use repo, email — dependencies are explicit and testable
    }
}
```

Dependencies are now visible in the constructor and trivially faked in tests — no container needed ([24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md), [Ch17 §02](../17-HostingDIConfig/02-DependencyInjection.md)).
</details>

---

## Problem 18: Introduce CQRS to a CRUD action

Convert a fat controller action that places an order into a command + handler.

<details>
<summary>Solution</summary>

```csharp
public record PlaceOrderCommand(int CustomerId, List<LineDto> Lines) : IRequest<int>;

public class PlaceOrderHandler(AppDbContext db) : IRequestHandler<PlaceOrderCommand, int> {
    public async Task<int> Handle(PlaceOrderCommand cmd, CancellationToken ct) {
        var order = Order.Place(cmd.CustomerId, cmd.Lines);   // domain enforces rules
        db.Orders.Add(order);
        await db.SaveChangesAsync(ct);
        return order.Id;
    }
}
// Thin controller / minimal API:
app.MapPost("/orders", (PlaceOrderCommand cmd, ISender m) => m.Send(cmd));
```

The controller is thin (delegates to the handler); business logic lives in the handler/domain ([18-CQRS.md](18-CQRS.md)).
</details>

---

## Problem 19: Write a query that bypasses the domain

Add a `GetOrderSummary` query projecting directly to a DTO.

<details>
<summary>Solution</summary>

```csharp
public record GetOrderSummary(int OrderId) : IRequest<OrderSummaryDto>;
public record OrderSummaryDto(int Id, decimal Total, string Status);

public class GetOrderSummaryHandler(AppDbContext db) : IRequestHandler<GetOrderSummary, OrderSummaryDto> {
    public Task<OrderSummaryDto> Handle(GetOrderSummary q, CancellationToken ct) =>
        db.Orders.Where(o => o.Id == q.OrderId)
                 .Select(o => new OrderSummaryDto(o.Id, o.Total, o.Status.ToString()))   // project
                 .FirstAsync(ct);
}
```

Reads **project to a DTO** (no domain model, no loading whole aggregates) — optimized for the view, unlike writes which go through the domain ([18-CQRS.md](18-CQRS.md)).
</details>

---

## Problem 20: Raise and handle a domain event

Have `Order.Place` raise an `OrderPlaced` event, handled to send a confirmation.

<details>
<summary>Solution</summary>

```csharp
public record OrderPlaced(int OrderId, int CustomerId) : IDomainEvent;

public class Order {
    private readonly List<IDomainEvent> _events = new();
    public IReadOnlyList<IDomainEvent> DomainEvents => _events;
    public static Order Place(int customerId, ...) {
        var o = new Order(customerId, ...);
        o._events.Add(new OrderPlaced(o.Id, customerId));   // record, don't dispatch
        return o;
    }
}
public class SendConfirmation : IDomainEventHandler<OrderPlaced> {
    public Task Handle(OrderPlaced e, CancellationToken ct) => _email.SendAsync(e.OrderId, ct);
}
// Infrastructure dispatches events after SaveChanges (e.g., a SaveChanges interceptor).
```

The aggregate records the event; infrastructure dispatches after persistence; one handler per reaction ([19-DomainEvents.md](19-DomainEvents.md)).
</details>

---

## Problem 21: Extract a vertical slice

Reorganize the order-placement code from layered folders into a single feature slice.

<details>
<summary>Solution</summary>

```
Features/PlaceOrder/
├── PlaceOrderEndpoint.cs     // app.MapPost("/orders", ...)
├── PlaceOrderCommand.cs      // the command + handler
├── PlaceOrderValidator.cs    // validation for THIS feature
└── PlaceOrderResponse.cs
```

Everything for "place order" lives together — changing the feature is localized to this folder; it's independent of other slices. The slice shares the **domain** (`Order`) and infrastructure (DbContext) but not application glue ([20-VerticalSlices.md](20-VerticalSlices.md)).
</details>

---

## Problem 22: Add tenant isolation with a global query filter

Ensure every `Order` query is scoped to the current tenant automatically.

<details>
<summary>Solution</summary>

```csharp
public class AppDbContext(ITenantContext tenant) : DbContext {
    protected override void OnModelCreating(ModelBuilder mb) {
        mb.Entity<Order>().HasQueryFilter(o => o.TenantId == tenant.TenantId);   // auto-applied
    }
}
```

The **global query filter** ([Ch19 §13](../19-EFCore/13-GlobalQueryFilters.md)) scopes *every* query to the tenant, so a forgotten manual `WHERE TenantId` can't leak data. Resolve `ITenantContext` from the authenticated identity, not client input ([21-MultiTenancy.md](21-MultiTenancy.md)).
</details>

---

## Problem 23: Add a feature flag

Gate a new pricing engine behind a runtime-changeable flag.

<details>
<summary>Solution</summary>

```csharp
builder.Services.AddFeatureManagement();   // backed by Azure App Configuration for dynamic control

public class PricingService(IFeatureManager features) {
    public async Task<decimal> PriceAsync(Cart cart) =>
        await features.IsEnabledAsync("NewPricingEngine")
            ? NewEngine(cart) : LegacyEngine(cart);
}
```

The flag toggles at runtime (no redeploy) when backed by App Configuration — decoupling release from deployment; remove the flag once fully rolled out ([22-FeatureFlags.md](22-FeatureFlags.md), [Ch35 §09](../35-Azure/09-AppConfig.md)).
</details>

---

## Problem 24: Version an API

Serve v1 and v2 of an orders endpoint so v1 clients aren't broken.

<details>
<summary>Solution</summary>

```csharp
builder.Services.AddApiVersioning(o => {
    o.DefaultApiVersion = new ApiVersion(1, 0);
    o.ReportApiVersions = true;
}).AddApiExplorer(o => o.GroupNameFormat = "'v'VVV");
```
```csharp
[ApiVersion("1.0"), ApiVersion("2.0")]
[Route("api/v{version:apiVersion}/orders")]
public class OrdersController : ControllerBase {
    [HttpGet, MapToApiVersion("1.0")] public IActionResult GetV1() => ...;
    [HttpGet, MapToApiVersion("2.0")] public IActionResult GetV2() => ...;   // breaking changes here
}
```

`/api/v1/orders` and `/api/v2/orders` coexist; introduce breaking changes in v2 without breaking v1; deprecate v1 with notice before retiring ([23-Versioning.md](23-Versioning.md)).
</details>

---

## Problem 25: Fix sync-over-async in a library

```csharp
public string GetConfig(string key) =>
    _httpClient.GetStringAsync($"/config/{key}").Result;   // ✗ in a library
```

<details>
<summary>Solution</summary>

```csharp
public async Task<string> GetConfigAsync(string key, CancellationToken ct = default) =>
    await _httpClient.GetStringAsync($"/config/{key}", ct).ConfigureAwait(false);
```

Make it async (no `.Result` → no starvation/deadlock), **accept and pass a `CancellationToken`**, and use **`ConfigureAwait(false)`** because it's library code that doesn't need the caller's context ([05-AsyncIdioms.md](05-AsyncIdioms.md), [24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md)).
</details>

---

## Problem 26: Implement the outbox pattern (conceptually)

An order placement must reliably publish an `OrderPlaced` integration event. Avoid the dual-write problem.

<details>
<summary>Solution</summary>

```csharp
// 1) In the SAME transaction as the order, write the event to an outbox table:
db.Orders.Add(order);
db.OutboxMessages.Add(new OutboxMessage(typeof(OrderPlaced).Name,
    JsonSerializer.Serialize(new OrderPlaced(order.Id))));
await db.SaveChangesAsync(ct);   // order + outbox row commit atomically

// 2) A separate background worker reads unpublished outbox rows, publishes to the broker,
//    and marks them sent (at-least-once; consumers are idempotent).
```

The DB change and the outbox row commit together, so the event is published **iff** the order was saved — no dual-write race ([19-DomainEvents.md](19-DomainEvents.md), [Ch24 §07](../24-Messaging/07-Patterns.md)).
</details>

---

## Problem 27: Shrink the public surface

A utility project exposes everything `public`. Reduce the surface and keep tests working.

<details>
<summary>Solution</summary>

```csharp
public class JsonExporter { }       // the one type consumers actually use
internal class JsonFormatter { }    // implementation detail — was public
internal class FieldMapper { }      // implementation detail — was public
```
```csharp
// In the .csproj, so tests can still reach internals:
[assembly: InternalsVisibleTo("MyApp.Utils.Tests")]
```

Default to **`internal`**; expose only the deliberate public contract; use `[InternalsVisibleTo]` for tests rather than making everything public ([25-CodeOrganization.md](25-CodeOrganization.md)).
</details>

---

## Problem 28: Decide: repository or not?

You're building a CRUD admin panel over EF Core. A teammate proposes a generic `Repository<T>`. Argue for/against and decide.

<details>
<summary>Solution</summary>

**Against (and the decision)**: `DbContext`/`DbSet<T>` is already a Unit of Work + repository. A generic `Repository<T>` would duplicate it, likely **leak `IQueryable`** (no real abstraction) or **hide EF Core's power** (projections, `AsNoTracking`, `Include` — risking N+1/over-fetch). For a CRUD panel, use **`DbContext`/`DbSet` directly** (or CQRS handlers using EF Core).

**When you'd reconsider**: if the domain must not reference EF Core (Clean architecture) or you have complex repeated queries for an aggregate, introduce a **specific** `IOrderRepository` with intention-revealing methods — not a generic wrapper ([17-RepositoryUnitOfWork.md](17-RepositoryUnitOfWork.md)).
</details>

---

## Problem 29: Spot the captive dependency

```csharp
builder.Services.AddSingleton<CacheWarmer>();   // singleton
public class CacheWarmer(AppDbContext db) { }    // DbContext is scoped
```

What's wrong and how to fix it?

<details>
<summary>Solution</summary>

A **captive dependency**: a **singleton** captures a **scoped** `DbContext`, keeping one DbContext alive for the app's lifetime (DbContext isn't thread-safe and accumulates tracked entities — corruption/leaks). Fix by resolving a scope per use:

```csharp
public class CacheWarmer(IServiceScopeFactory scopeFactory) {
    public async Task WarmAsync(CancellationToken ct) {
        using var scope = scopeFactory.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        // use db within this scope
    }
}
```

Match lifetimes; use `IServiceScopeFactory` to create a scope for scoped dependencies inside a singleton ([24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md), [Ch17 §03](../17-HostingDIConfig/03-Lifetimes.md)).
</details>

---

## Problem 30: Choose the architecture

A startup is building a new SaaS product: small team, evolving requirements, a handful of bounded areas (orders, billing, catalog), Azure-hosted. Recommend an architecture and justify.

<details>
<summary>Solution</summary>

**Start with a modular monolith** ([15-SolutionLayout.md](15-SolutionLayout.md)):

- **One deployable** — simplest to build/test/deploy for a small team and evolving requirements (no distributed-systems tax — [24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md) warns against premature microservices).
- **Strong module boundaries** — `Orders`, `Billing`, `Catalog` as modules with public contracts and `internal` internals, communicating via interfaces/domain events ([19-DomainEvents.md](19-DomainEvents.md)) — microservice-like boundaries **without** the complexity, and **easy to extract** a module into a service later if scaling/team needs justify it.
- **Within modules**: vertical slices ([20-VerticalSlices.md](20-VerticalSlices.md)) + lightweight CQRS ([18-CQRS.md](18-CQRS.md)) for change-locality; rich domain models where there's real complexity (billing), anemic/CRUD where there isn't (catalog admin).
- **Multi-tenancy** via per-row + global query filters initially ([21-MultiTenancy.md](21-MultiTenancy.md)), feature flags for safe rollout ([22-FeatureFlags.md](22-FeatureFlags.md)), and Aspire ([Ch33](../33-Aspire/README.md)) to compose it on Azure.

Defer microservices until a concrete need (independent scaling, separate team cadence) appears — the modular monolith preserves that option cheaply.
</details>

---

These problems exercise the design layer: applying OCP, composing with decorators, choosing results over exceptions, getting equality right, and inverting dependencies. Together with problems 1–10, you can now recognize *and reflexively fix* the full spectrum of C# design and idiom issues — the mark of an expert.

→ Back to [Chapter 36 README](README.md) · [Book Home](../README.md)
