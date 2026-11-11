# Chapter 31 — Testing — Coding Problems

---

## Problem 1: Test a method that throws

Write xUnit tests for `Account.Withdraw` covering success, insufficient funds, and negative amount.

```csharp
public class Account(decimal balance) {
    public decimal Balance { get; private set; } = balance;
    public void Withdraw(decimal amount) {
        if (amount <= 0) throw new ArgumentOutOfRangeException(nameof(amount));
        if (amount > Balance) throw new InvalidOperationException("Insufficient funds");
        Balance -= amount;
    }
}
```

<details><summary>Solution</summary>

```csharp
public class AccountTests {
    [Fact]
    public void Withdraw_ValidAmount_ReducesBalance() {
        var account = new Account(100m);
        account.Withdraw(30m);
        Assert.Equal(70m, account.Balance);
    }

    [Fact]
    public void Withdraw_MoreThanBalance_Throws() {
        var account = new Account(100m);
        var ex = Assert.Throws<InvalidOperationException>(() => account.Withdraw(200m));
        Assert.Equal("Insufficient funds", ex.Message);
        Assert.Equal(100m, account.Balance);   // balance unchanged
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-10)]
    public void Withdraw_NonPositive_Throws(decimal amount) {
        var account = new Account(100m);
        Assert.Throws<ArgumentOutOfRangeException>(() => account.Withdraw(amount));
    }
}
```

Note testing that state is unchanged on failure — a common omission.

</details>

---

## Problem 2: Parameterized test with computed data

Test a `Fibonacci(n)` function for several inputs using `MemberData`.

<details><summary>Solution</summary>

```csharp
public class FibTests {
    public static IEnumerable<object[]> Cases => new[] {
        new object[] { 0, 0 },
        new object[] { 1, 1 },
        new object[] { 2, 1 },
        new object[] { 10, 55 },
    };

    [Theory]
    [MemberData(nameof(Cases))]
    public void Fibonacci_ReturnsExpected(int n, int expected) =>
        Assert.Equal(expected, Math.Fibonacci(n));

    // Strongly-typed alternative (xUnit v3):
    public static TheoryData<int, int> TypedCases => new() {
        { 0, 0 }, { 1, 1 }, { 10, 55 },
    };
    [Theory, MemberData(nameof(TypedCases))]
    public void Fibonacci_Typed(int n, int expected) =>
        Assert.Equal(expected, Math.Fibonacci(n));
}
```

`InlineData` for literals; `MemberData`/`TheoryData` when data is computed or complex.

</details>

---

## Problem 3: Test an async method with a fixture

Test a `UserRepository` backed by an in-memory SQLite database, sharing the connection across tests in the class.

<details><summary>Solution</summary>

```csharp
public class RepoFixture : IDisposable {
    public SqliteConnection Connection { get; }
    public RepoFixture() {
        Connection = new SqliteConnection("DataSource=:memory:");
        Connection.Open();   // keep open so the in-memory DB survives
        // create schema...
    }
    public void Dispose() => Connection.Dispose();
}

public class UserRepositoryTests : IClassFixture<RepoFixture>, IAsyncLifetime {
    private readonly UserRepository _repo;
    public UserRepositoryTests(RepoFixture fixture) => _repo = new UserRepository(fixture.Connection);

    public async Task InitializeAsync() => await _repo.ClearAsync();   // reset per test
    public Task DisposeAsync() => Task.CompletedTask;

    [Fact]
    public async Task AddAndGet_RoundTrips() {
        await _repo.AddAsync(new User(1, "Alice"));
        var fetched = await _repo.GetAsync(1);
        Assert.Equal("Alice", fetched!.Name);
    }
}
```

`IClassFixture` shares the expensive connection; `IAsyncLifetime.InitializeAsync` resets state per test so they stay independent. Keep the SQLite connection open or the DB vanishes.

</details>

---

## Problem 4: Mock dependencies with Moq

Test `OrderService.Place` verifies it charges the gateway and sends a confirmation email only on success.

```csharp
public class OrderService(IPaymentGateway gateway, IEmailSender email) {
    public bool Place(Order order) {
        if (!gateway.Charge(order.Total)) return false;
        email.Send(order.CustomerEmail, "Confirmed");
        return true;
    }
}
```

<details><summary>Solution</summary>

```csharp
public class OrderServiceTests {
    [Fact]
    public void Place_PaymentSucceeds_SendsEmail() {
        var gateway = new Mock<IPaymentGateway>();
        var email = new Mock<IEmailSender>();
        gateway.Setup(g => g.Charge(100m)).Returns(true);

        var sut = new OrderService(gateway.Object, email.Object);
        bool result = sut.Place(new Order { Total = 100m, CustomerEmail = "a@b.com" });

        Assert.True(result);
        email.Verify(e => e.Send("a@b.com", "Confirmed"), Times.Once);
    }

    [Fact]
    public void Place_PaymentFails_DoesNotSendEmail() {
        var gateway = new Mock<IPaymentGateway>();
        var email = new Mock<IEmailSender>();
        gateway.Setup(g => g.Charge(It.IsAny<decimal>())).Returns(false);

        var sut = new OrderService(gateway.Object, email.Object);
        bool result = sut.Place(new Order { Total = 100m, CustomerEmail = "a@b.com" });

        Assert.False(result);
        email.Verify(e => e.Send(It.IsAny<string>(), It.IsAny<string>()), Times.Never);
    }
}
```

The second test verifies the *negative* path — no email on failure. Verifying `Times.Never` is as important as `Times.Once`.

</details>

---

## Problem 5: Same test with NSubstitute

Rewrite Problem 4's success test using NSubstitute.

<details><summary>Solution</summary>

```csharp
[Fact]
public void Place_PaymentSucceeds_SendsEmail() {
    var gateway = Substitute.For<IPaymentGateway>();
    var email = Substitute.For<IEmailSender>();
    gateway.Charge(100m).Returns(true);

    var sut = new OrderService(gateway, email);
    bool result = sut.Place(new Order { Total = 100m, CustomerEmail = "a@b.com" });

    result.Should().BeTrue();
    email.Received(1).Send("a@b.com", "Confirmed");
    gateway.Received().Charge(100m);
}
```

No `.Object`, `.Returns()` directly on the call, `.Received()` to verify. Cleaner syntax.

</details>

---

## Problem 6: Wrap a third-party SDK for testability

A class uses `StripeClient` (concrete, hard to mock) directly. Make it testable.

```csharp
public class CheckoutService {
    private readonly StripeClient _stripe = new(apiKey);
    public bool Charge(decimal amount) => _stripe.CreateCharge(amount).Succeeded;
}
```

<details><summary>Solution</summary>

```csharp
// 1. Define your own interface (a seam you own)
public interface IPaymentGateway {
    bool Charge(decimal amount);
}

// 2. Adapter wrapping the SDK
public class StripeGateway(StripeClient client) : IPaymentGateway {
    public bool Charge(decimal amount) => client.CreateCharge(amount).Succeeded;
}

// 3. Service depends on the interface
public class CheckoutService(IPaymentGateway gateway) {
    public bool Charge(decimal amount) => gateway.Charge(amount);
}

// 4. Test mocks YOUR interface, not Stripe's types
[Fact]
public void Charge_DelegatesToGateway() {
    var gateway = Substitute.For<IPaymentGateway>();
    gateway.Charge(50m).Returns(true);
    var sut = new CheckoutService(gateway);
    sut.Charge(50m).Should().BeTrue();
}
```

Don't mock types you don't own. Wrap behind an interface, mock the interface. The thin `StripeGateway` adapter is tested separately (or via integration tests).

</details>

---

## Problem 7: Integration test with WebApplicationFactory

Test that `GET /api/products/1` returns 200 and the right product, with a fake repository.

<details><summary>Solution</summary>

```csharp
// In the API's Program.cs (end of file):  public partial class Program;

public class ProductApiTests : IClassFixture<WebApplicationFactory<Program>> {
    private readonly WebApplicationFactory<Program> _factory;

    public ProductApiTests(WebApplicationFactory<Program> factory) =>
        _factory = factory.WithWebHostBuilder(b => b.ConfigureTestServices(services => {
            services.RemoveAll<IProductRepository>();
            services.AddSingleton<IProductRepository>(new FakeProductRepository(
                new Product(1, "Widget", 9.99m)));
        }));

    [Fact]
    public async Task GetProduct_Existing_Returns200() {
        var client = _factory.CreateClient();
        var response = await client.GetAsync("/api/products/1");

        response.StatusCode.Should().Be(HttpStatusCode.OK);
        var product = await response.Content.ReadFromJsonAsync<Product>();
        product!.Name.Should().Be("Widget");
    }

    [Fact]
    public async Task GetProduct_Missing_Returns404() {
        var client = _factory.CreateClient();
        var response = await client.GetAsync("/api/products/999");
        response.StatusCode.Should().Be(HttpStatusCode.NotFound);
    }
}
```

Exercises the full pipeline (routing, controller, serialization) with a fake repo swapped in via `ConfigureTestServices`.

</details>

---

## Problem 8: Property-based test for a round-trip

Write an FsCheck property verifying that your JSON serializer round-trips any `Person`.

<details><summary>Solution</summary>

```csharp
public record Person(string Name, int Age, bool Active);

public class SerializationProperties {
    [Property]
    public bool Json_RoundTrips(Person original) {
        string json = JsonSerializer.Serialize(original);
        Person? restored = JsonSerializer.Deserialize<Person>(json);
        return original == restored;   // records have value equality
    }

    // Property for a known invariant
    [Property]
    public bool Reverse_Twice_IsIdentity(int[] xs) =>
        xs.Reverse().Reverse().SequenceEqual(xs);
}
```

FsCheck generates many random `Person` values (including empty strings, negative ages, `int.MaxValue`) and shrinks any failure to a minimal case. The round-trip property is the most broadly useful kind. (You may need a custom `Arbitrary` if `Name` could be null and your serializer can't handle it.)

</details>

---

## Problem 9: Generate realistic test data with Bogus

Create a faker that generates valid `Customer` objects for seeding tests, reproducibly.

<details><summary>Solution</summary>

```csharp
public static class CustomerFaker {
    public static Faker<Customer> Create() {
        Randomizer.Seed = new Random(12345);   // reproducible
        return new Faker<Customer>()
            .RuleFor(c => c.Id, f => f.IndexFaker + 1)
            .RuleFor(c => c.Name, f => f.Name.FullName())
            .RuleFor(c => c.Email, (f, c) => f.Internet.Email(c.Name))
            .RuleFor(c => c.Age, f => f.Random.Int(18, 90))
            .RuleFor(c => c.Country, f => f.Address.Country());
    }
}

[Fact]
public void Repository_HandlesManyCustomers() {
    var customers = CustomerFaker.Create().Generate(100);
    var repo = new InMemoryCustomerRepo();
    foreach (var c in customers) repo.Add(c);
    repo.Count.Should().Be(100);
    repo.GetByEmail(customers[0].Email).Should().NotBeNull();
}
```

The fixed seed makes the generated data deterministic across runs — failures are reproducible. Bogus complements FsCheck: realistic data here, adversarial edge cases there.

</details>

---

## Problem 10: Benchmark two approaches

Benchmark `List.Contains` (linear) vs `HashSet.Contains` (hash) for membership testing, reporting allocations.

<details><summary>Solution</summary>

```csharp
[MemoryDiagnoser]
public class MembershipBench {
    [Params(100, 10_000)]
    public int N;

    private List<int> _list = null!;
    private HashSet<int> _set = null!;
    private int _target;

    [GlobalSetup]
    public void Setup() {
        _list = Enumerable.Range(0, N).ToList();
        _set = new HashSet<int>(_list);
        _target = N - 1;   // worst case for the list (last element)
    }

    [Benchmark(Baseline = true)]
    public bool ListContains() => _list.Contains(_target);

    [Benchmark]
    public bool HashSetContains() => _set.Contains(_target);
}

// Program.cs
BenchmarkRunner.Run<MembershipBench>();
```

Run `dotnet run -c Release`. Expected: `ListContains` grows with N (O(n)); `HashSetContains` stays flat (O(1)), with the gap widening at N=10,000. Returning the `bool` prevents dead-code elimination; `[Params]` shows the scaling difference. This quantifies the "use the right collection" lesson from [Chapter 07](../07-Collections/README.md).

</details>

---

## More practice: real dependencies, components, strategy

---

## Problem 11: A data-driven xUnit theory

Test a `Calculator.Add` with several input rows using one test method.

<details>
<summary>Solution</summary>

```csharp
public class CalculatorTests {
    [Theory]
    [InlineData(2, 3, 5)]
    [InlineData(-1, 1, 0)]
    [InlineData(int.MaxValue, 0, int.MaxValue)]
    public void Add_returns_sum(int a, int b, int expected)
        => Assert.Equal(expected, new Calculator().Add(a, b));
}
```

`[Theory]` + `[InlineData]` runs the same logic for each row — no duplicated tests.
</details>

---

## Problem 12: Unit test with a mocked dependency

`OrderService.PlaceAsync` saves an order via `IOrderRepository` and sends a confirmation via `IEmailSender`. Test that a valid order is saved and an email sent.

<details>
<summary>Solution</summary>

```csharp
[Fact]
public async Task PlaceAsync_saves_and_emails() {
    var repo = Substitute.For<IOrderRepository>();
    var email = Substitute.For<IEmailSender>();
    var sut = new OrderService(repo, email);

    await sut.PlaceAsync(new Order { Id = 1, Total = 100 });

    await repo.Received(1).SaveAsync(Arg.Is<Order>(o => o.Id == 1));
    await email.Received(1).SendAsync(Arg.Any<string>(), Arg.Any<string>());
}
```

Mock the collaborators (NSubstitute); verify the interactions that *are* the behavior (saved once, emailed once). Don't over-verify.
</details>

---

## Problem 13: Make a time-dependent class testable

`SubscriptionService.IsExpired` compares against `DateTime.UtcNow`, so it can't be tested deterministically. Refactor and test.

<details>
<summary>Solution</summary>

```csharp
public class SubscriptionService(TimeProvider clock) {
    public bool IsExpired(Subscription s) => s.ExpiresAt < clock.GetUtcNow();
}

[Fact]
public void IsExpired_true_after_expiry() {
    var clock = new FakeTimeProvider(new DateTimeOffset(2026, 1, 2, 0, 0, 0, TimeSpan.Zero));
    var sut = new SubscriptionService(clock);
    sut.IsExpired(new Subscription { ExpiresAt = new DateTime(2026, 1, 1) }).Should().BeTrue();
}
```

Inject **`TimeProvider`** (not `DateTime.UtcNow`) and use `FakeTimeProvider` (Microsoft.Extensions.TimeProvider.Testing) to control "now" — deterministic ([Ch02 §06](../14-BCL/02-DateTimeAndTime.md)).
</details>

---

## Problem 14: Assert object equivalence

An API returns a `CustomerDto`. Assert it matches the expected DTO without a dozen property checks.

<details>
<summary>Solution</summary>

```csharp
actual.Should().BeEquivalentTo(new CustomerDto {
    Id = 5, Name = "Ada", Email = "ada@example.com"
}, opts => opts.Excluding(c => c.LastSeenAt));   // exclude a volatile field
```

`BeEquivalentTo` compares **structurally** (member-by-member), with `Excluding` for volatile fields (timestamps) — one line instead of many asserts ([04-FluentAssertions.md](04-Assertions.md)).
</details>

---

## Problem 15: Integration test with WebApplicationFactory

Test that `GET /products` returns 200 and a non-empty list, hitting the real pipeline.

<details>
<summary>Solution</summary>

```csharp
public class ProductApiTests : IClassFixture<WebApplicationFactory<Program>> {
    private readonly HttpClient _client;
    public ProductApiTests(WebApplicationFactory<Program> f) => _client = f.CreateClient();

    [Fact]
    public async Task Get_products_returns_ok_with_items() {
        var resp = await _client.GetAsync("/products");
        resp.StatusCode.Should().Be(HttpStatusCode.OK);
        var items = await resp.Content.ReadFromJsonAsync<List<Product>>();
        items.Should().NotBeNull().And.NotBeEmpty();
    }
}
// Ensure Program is accessible: add `public partial class Program { }` in the app.
```

Requests traverse the full production pipeline in-memory ([05-IntegrationTests.md](05-IntegrationTesting.md)).
</details>

---

## Problem 16: Replace a dependency in an integration test

In the integration test, swap the real `IEmailSender` for a fake so no real emails are sent.

<details>
<summary>Solution</summary>

```csharp
var client = factory.WithWebHostBuilder(b => {
    b.ConfigureTestServices(services => {
        services.RemoveAll<IEmailSender>();
        services.AddSingleton<IEmailSender, FakeEmailSender>();
    });
}).CreateClient();
```

`ConfigureTestServices` runs after the app's registrations, so it overrides them. Substitute external/nondeterministic deps; keep the rest real.
</details>

---

## Problem 17: Integration test against a real database (Testcontainers)

Spin up a real PostgreSQL for repository tests.

<details>
<summary>Solution</summary>

```csharp
public class OrderRepoTests : IAsyncLifetime {
    private readonly PostgreSqlContainer _db = new PostgreSqlBuilder().WithImage("postgres:16").Build();

    public async Task InitializeAsync() {
        await _db.StartAsync();
        await using var ctx = CreateContext(_db.GetConnectionString());
        await ctx.Database.MigrateAsync();           // apply real migrations
    }
    public Task DisposeAsync() => _db.DisposeAsync().AsTask();

    [Fact]
    public async Task Saves_and_loads() {
        await using var ctx = CreateContext(_db.GetConnectionString());
        ctx.Orders.Add(new Order { Total = 50 });
        await ctx.SaveChangesAsync();
        (await ctx.Orders.CountAsync()).Should().Be(1);
    }
}
```

A real DB validates SQL, constraints, and migrations — fidelity the InMemory provider can't give ([06-TestContainers.md](08-TestContainers.md)).
</details>

---

## Problem 18: Test a Blazor component (bUnit)

Render `Counter`, click the button, assert the count.

<details>
<summary>Solution</summary>

```csharp
public class CounterTests : TestContext {
    [Fact]
    public void Clicking_increments() {
        var cut = RenderComponent<Counter>();
        cut.Find("button").Click();
        cut.Find("p").MarkupMatches("<p>Count: 1</p>");
    }
}
```

In-memory render; `Click()` runs the handler and re-renders; `MarkupMatches` asserts semantically ([07-Bunit.md](09-bUnit.md), [Ch14 §12](../27-Blazor/12-Testing.md)).
</details>

---

## Problem 19: Benchmark string concatenation vs StringBuilder

Set up a BenchmarkDotNet comparison reporting time and allocations.

<details>
<summary>Solution</summary>

```csharp
[MemoryDiagnoser]
public class ConcatBenchmarks {
    private readonly string[] _parts = Enumerable.Range(0, 100).Select(i => i.ToString()).ToArray();

    [Benchmark(Baseline = true)]
    public string Concat() {
        var s = "";
        foreach (var p in _parts) s += p;     // returns result → no dead-code elimination
        return s;
    }

    [Benchmark]
    public string Builder() {
        var sb = new StringBuilder();
        foreach (var p in _parts) sb.Append(p);
        return sb.ToString();
    }
}
// Program.cs (Release): BenchmarkRunner.Run<ConcatBenchmarks>();
```

`[MemoryDiagnoser]` reports allocations (the real story — `+=` is O(n²) allocations). Return the result to avoid elimination; run Release, not attached ([08-BenchmarkDotNet.md](../32-Performance/02-BenchmarkDotNet.md)).
</details>

---

## Problem 20: Property-based test for a round-trip

Assert that serializing then deserializing an `Order` yields an equal object, for all generated orders.

<details>
<summary>Solution</summary>

```csharp
[Property]
public Property Json_roundtrips(Order order) {
    var json = JsonSerializer.Serialize(order);
    var back = JsonSerializer.Deserialize<Order>(json);
    return (back == order).ToProperty();
}
```

FsCheck generates ~100 random orders (including edge cases) and shrinks any failure to the minimal counterexample ([09-PropertyBased.md](06-PropertyBased.md)). Round-trip is a classic property.
</details>

---

## Problem 21: Generate realistic test data with Bogus

Create 50 realistic, reproducible `Customer` records for a seed/test.

<details>
<summary>Solution</summary>

```csharp
var faker = new Faker<Customer>()
    .UseSeed(123)                                            // deterministic
    .RuleFor(c => c.Id, f => f.Random.Guid())
    .RuleFor(c => c.Name, f => f.Name.FullName())
    .RuleFor(c => c.Email, (f, c) => f.Internet.Email(c.Name))
    .RuleFor(c => c.CreatedAt, f => f.Date.Past());

var customers = faker.Generate(50);
```

Bogus gives realistic, varied data; `UseSeed` makes it reproducible so tests asserting on it don't flake ([09-PropertyBased.md](06-PropertyBased.md)).
</details>

---

## Problem 22: Test an `[Authorize]` endpoint

Integration-test a protected `GET /admin/stats` endpoint by injecting a test principal.

<details>
<summary>Solution</summary>

```csharp
public class TestAuthHandler(IOptionsMonitor<AuthenticationSchemeOptions> o, ILoggerFactory l, UrlEncoder e)
    : AuthenticationHandler<AuthenticationSchemeOptions>(o, l, e) {
    protected override Task<AuthenticateResult> HandleAuthenticateAsync() {
        var claims = new[] { new Claim(ClaimTypes.Name, "tester"), new Claim(ClaimTypes.Role, "Admin") };
        var principal = new ClaimsPrincipal(new ClaimsIdentity(claims, "Test"));
        return Task.FromResult(AuthenticateResult.Success(new AuthenticationTicket(principal, "Test")));
    }
}
// In the test factory:
b.ConfigureTestServices(s => s.AddAuthentication("Test")
    .AddScheme<AuthenticationSchemeOptions, TestAuthHandler>("Test", _ => { }));
// client.DefaultRequestHeaders.Authorization = new("Test");
```

The test handler injects a known principal with the `Admin` role, so the authorization policy is exercised without a real identity provider ([05-IntegrationTests.md](05-IntegrationTesting.md)).
</details>

---

## Problem 23: Spot the flaky test

```csharp
[Fact]
public async Task Recent_orders_excludes_old() {
    var orders = await _service.GetRecentAsync();   // "recent" = created in last 24h
    orders.Should().OnlyContain(o => o.CreatedAt > DateTime.UtcNow.AddDays(-1));
}
```

Why might this flake, and how do you fix it?

<details>
<summary>Solution</summary>

It depends on **real wall-clock time** (`DateTime.UtcNow`) and on data created at unknown times — non-deterministic. The "now" used inside the service may differ from the assertion's `UtcNow`, and seeded data ages. Fix by injecting **`TimeProvider`** into the service and the test, controlling "now," and seeding data relative to that fixed time:

```csharp
var clock = new FakeTimeProvider(fixedNow);
// service uses clock.GetUtcNow(); seed one order at fixedNow-1h and one at fixedNow-2d;
// assert against fixedNow, not DateTime.UtcNow.
```

Eliminating the wall-clock nondeterminism makes it reliable ([10-TestStrategy.md](07-TestStrategy.md)).
</details>

---

## Problem 24: Choose the test level

For each, pick unit / integration / E2E and justify: (a) a discount-calculation algorithm with many rules, (b) "POST /orders persists and returns 201", (c) "user can complete checkout in the browser", (d) an EF Core query with a complex `GroupBy`.

<details>
<summary>Solution</summary>

- **(a) Discount algorithm → unit** (mocked/isolated): logic-rich, many branches — cheapest to cover exhaustively in isolation.
- **(b) POST /orders → integration** (`WebApplicationFactory` + real/Testcontainers DB): tests the seam — routing, binding, validation, persistence, 201 — end-to-end in-process.
- **(c) Checkout in browser → E2E** (Playwright): a critical real-browser user journey; keep these few.
- **(d) Complex EF GroupBy → integration** against a **real DB** (Testcontainers): the InMemory provider may not translate/behave like real SQL, hiding query bugs ([06-TestContainers.md](08-TestContainers.md)).
</details>

---

## Problem 25: Fix an over-mocked, brittle test

```csharp
[Fact]
public void Process_calls_steps_in_order() {
    // mocks every internal helper and asserts each is called in sequence
    _validator.Verify(...); _mapper.Verify(...); _repo.Verify(...); _logger.Verify(...);
}
```

Why is this brittle, and what's better?

<details>
<summary>Solution</summary>

It asserts the **implementation** (which internal calls happen, in what order), so any harmless refactor (reordering, inlining a helper) breaks it even though behavior is unchanged — and it doesn't actually verify the *outcome*. Better: test the **behavior** — given an input, assert the observable result/effect:

```csharp
[Fact]
public async Task Process_persists_a_valid_mapped_entity() {
    var repo = Substitute.For<IRepo>();
    var sut = new Processor(new RealValidator(), new RealMapper(), repo);
    await sut.ProcessAsync(validInput);
    await repo.Received(1).SaveAsync(Arg.Is<Entity>(e => e.Name == "expected"));
}
```

Mock only the meaningful boundary (the repository), use real internals where cheap, and assert the **outcome** — robust to refactors ([03-Mocking.md](03-Mocking.md), [10-TestStrategy.md](07-TestStrategy.md)).
</details>

---

These problems cover the full testing toolkit: xUnit facts/theories/fixtures, async tests, Moq + NSubstitute, wrapping un-mockable SDKs, integration tests with `WebApplicationFactory`, property-based round-trips, Bogus data, and rigorous benchmarking.

→ Back to [Chapter 16 README](README.md). Next chapter: [Chapter 17 — Best Practices](../36-BestPractices/README.md).
