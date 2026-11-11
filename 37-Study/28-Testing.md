# 28 — Testing (xUnit, mocking, integration, benchmarking)

## ⚡ 30-second answer

**xUnit** is the .NET default: it creates a **new test class instance per test method** (so isolation is automatic), uses the **constructor for setup and `Dispose` for teardown** instead of `[SetUp]`/`[TearDown]`, and shares expensive resources through `IClassFixture`/`ICollectionFixture`. **Mocking** works only through **seams** — interfaces, `virtual`/`abstract` members — because libraries like Moq generate a runtime proxy subclass; that is precisely *why* dependency injection makes code testable. Mock what you own and what you would otherwise have to reach across a network for; use real objects for DTOs and in-memory **fakes** for stateful dependencies. Integration tests use **`WebApplicationFactory<Program>`** to run the real pipeline in memory, and **Testcontainers** for a real database.

---

## Core mechanics

**xUnit lifecycle** — one instance per test, no shared state:
```csharp
public class OrderTests : IDisposable {
    private readonly SqliteConnection _conn;
    public OrderTests()      { _conn = Open(); }   // runs before EACH test
    public void Dispose()    { _conn.Dispose(); }  // runs after EACH test

    [Fact] public void Creates_order() { ... }
    [Theory]
    [InlineData(1, 1, 2)]
    [InlineData(2, 3, 5)]
    public void Adds(int a, int b, int expected) => Assert.Equal(expected, a + b);
}
```
For async setup/teardown implement **`IAsyncLifetime`** (`InitializeAsync`/`DisposeAsync`) — a constructor cannot be awaited.

**Sharing expensive resources**:
```csharp
public class OrderTests : IClassFixture<DbFixture> { ... }   // one instance per test CLASS

[CollectionDefinition("db")] public class DbCollection : ICollectionFixture<DbFixture> { }
[Collection("db")] public class CustomerTests { ... }        // shared across CLASSES
```
Classes in the same collection do **not** run in parallel — that is often the point.

**Mocking**:
```csharp
var repo = new Mock<IOrderRepository>();
repo.Setup(r => r.Get(1)).Returns(new Order { Id = 1 });
var sut = new OrderService(repo.Object);

sut.Process(1);
repo.Verify(r => r.Save(It.IsAny<Order>()), Times.Once);
```

**Making time testable** — inject `TimeProvider` (.NET 8+) rather than calling `DateTime.UtcNow`:
```csharp
public bool IsExpired(TimeProvider clock) => clock.GetUtcNow() > _expiry;
// test: var fake = new FakeTimeProvider(); fake.SetUtcNow(...);
```

**Integration testing** — the real pipeline, in memory:
```csharp
public class ApiTests : IClassFixture<WebApplicationFactory<Program>> {
    [Fact] public async Task Returns_200() {
        var client = _factory.WithWebHostBuilder(b =>
            b.ConfigureServices(s => s.RemoveAll<IPaymentGateway>()
                                      .AddSingleton<IPaymentGateway, FakeGateway>()))
            .CreateClient();
        var res = await client.GetAsync("/orders/1");
        Assert.Equal(HttpStatusCode.OK, res.StatusCode);
    }
}
```

---

## Comparison tables

| | xUnit | NUnit | MSTest |
|---|---|---|---|
| Test attribute | `[Fact]` / `[Theory]` | `[Test]` / `[TestCase]` | `[TestMethod]` / `[DataRow]` |
| Setup / teardown | **constructor / `Dispose`** | `[SetUp]` / `[TearDown]` | `[TestInitialize]` / `[TestCleanup]` |
| Instance per test | **yes** | no (one per class by default) | yes |
| Parallelism | across collections, by default | opt-in | opt-in |
| Feel | minimal, idiomatic C# | feature-rich, flexible asserts | Microsoft-standard, VS-integrated |

| Test double | What it does |
|---|---|
| **Dummy** | passed but never used (fills a parameter) |
| **Stub** | returns canned answers, no assertions |
| **Fake** | working lightweight implementation (in-memory repo) |
| **Mock** | records interactions, you **verify** them |
| **Spy** | a real object with some calls recorded |

| Level | Tests | Cost | Proportion |
|---|---|---|---|
| Unit | one class, dependencies faked | ms | most |
| Integration | real pipeline / real DB | seconds | some |
| End-to-end | deployed system | minutes | few |

---

## 🪤 Traps & gotchas

- **You cannot mock what is not a seam** — non-virtual methods, `sealed` classes, `static` methods, and extension methods cannot be overridden by a proxy. If a test is hard to write, that is a design signal: inject an interface.
- **`DateTime.Now`, `Guid.NewGuid()`, `new HttpClient()`, and `static` state are untestable seams.** Inject `TimeProvider`, an ID generator, `IHttpClientFactory`.
- **Over-verifying makes tests brittle** — asserting *every* interaction means harmless refactors break the suite. Verify the contract (the email was sent), not the choreography.
- **Do not mock types you do not own** — wrap the third-party SDK in your own interface and mock that; otherwise your tests encode someone else's API shape and break on their upgrades.
- **Do not mock DTOs, records, or value objects** — just construct a real one.
- **xUnit's constructor runs per test, not per class** — putting expensive setup there silently makes the suite crawl. That is what `IClassFixture` is for.
- **`async void` tests never fail properly** — the runner cannot await them, so exceptions are lost and the test "passes". Always `async Task`.
- **`Assert.Equal` on floating point** without a precision/tolerance argument is flaky. So is asserting on `DateTime.Now`, dictionary/`GetProperties()` ordering, or anything culture-dependent ([27-IO-Serialization.md](27-IO-Serialization.md)).
- **Top-level statements make `Program` internal** — `WebApplicationFactory<Program>` will not compile until you add `public partial class Program { }` or `InternalsVisibleTo` ([08b-CSharpVersionHistory.md](08b-CSharpVersionHistory.md)).
- **EF Core's InMemory provider is not a database** — no relational constraints, no transactions, different LINQ translation. It passes tests that fail in production; prefer SQLite in-memory or Testcontainers ([17-EFCore.md](17-EFCore.md)).
- **Shared state across parallel tests** (static caches, a shared database, the file system) produces order-dependent flakes. Isolate, or serialize them with a collection.
- **Never benchmark in a unit test** — `Stopwatch` assertions are flaky on CI. Use BenchmarkDotNet in a separate Release-mode project.

---

## ❓ Likely questions

**Q: How does xUnit's lifecycle differ from NUnit's?**
A: xUnit constructs a **new instance of the test class per test method** and uses the constructor/`Dispose` for setup/teardown — no `[SetUp]` attributes. NUnit reuses one instance per class by default and uses attributes. xUnit's model makes cross-test contamination structurally impossible.

**Q: How do you share an expensive resource between tests?**
A: `IClassFixture<T>` for one test class, `ICollectionFixture<T>` for several. The fixture is constructed once and injected via the test class constructor.

**Q: `[Fact]` vs `[Theory]`?**
A: `[Fact]` is a single test with no inputs. `[Theory]` is parameterized, fed by `[InlineData]`, `[MemberData]`, or `[ClassData]`.

**Q: What can you not mock, and why?**
A: Anything without a virtual dispatch point — non-virtual methods, sealed classes, statics, extension methods — because mocking libraries generate a proxy subclass and override members. This is the argument for depending on interfaces.

**Q: When should you *not* use a mock?**
A: For value objects (construct a real one), for stateful dependencies where an in-memory **fake** is clearer, and for third-party types you do not own (wrap them first).

**Q: How do you test code that depends on the current time?**
A: Inject `TimeProvider` and use `FakeTimeProvider` in tests. Before .NET 8, an `IClock` interface. Never call `DateTime.UtcNow` directly in testable logic.

**Q: What is `WebApplicationFactory` for?**
A: Spinning up the real ASP.NET Core pipeline in memory (real routing, filters, middleware, model binding) with no network, so you can test the actual HTTP contract while swapping selected services for fakes.

**Q: How do you test against a real database without a shared server?**
A: **Testcontainers** — the test spins up a real database in Docker, isolated per run. Alternative: SQLite in-memory, keeping in mind its SQL dialect differs.

**Q: Unit vs integration test, and what should a test assert?**
A: A unit test covers one unit of behaviour with in-process dependencies; once it crosses a process boundary (DB, HTTP, file system) it is an integration test. Either way, assert **observable behaviour and the public contract**, not internals — if a behaviour-preserving refactor breaks the test, the test was asserting the wrong thing.

---

## 🎓 Senior Extra

- **How mocking libraries work**: Moq and NSubstitute use **Castle DynamicProxy** to emit a subclass/interface implementation at runtime and intercept virtual members. That explains every limitation (no statics, no sealed, no non-virtual) and why they are **reflection-emit based** and therefore not Native AOT friendly ([26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md)).
- **Strict vs loose mocks**: loose (Moq's default) returns `default` for unconfigured calls — convenient, but it can hide a missing setup and make a test pass for the wrong reason. `MockBehavior.Strict` throws on any unconfigured call: harsher, more precise.
- **Property-based testing** (FsCheck, CsCheck) asserts *invariants* over generated inputs — "serialize then deserialize equals the original", "the result is always sorted" — and **shrinks** a failure to a minimal counterexample. It finds the edge cases example-based tests never think of.
- **Mutation testing** (Stryker.NET) measures whether your tests would actually *catch* a bug by mutating the code and checking that tests fail. It is the honest answer to "we have 90% coverage" — coverage says a line ran, not that anything asserted on it.
- **BenchmarkDotNet** must run in **Release**, out of process, with warmup — it handles JIT tiering, dead-code elimination (return a value or use `Consumer`), and reports allocations via `[MemoryDiagnoser]`. A `Stopwatch` in a test measures the JIT, not your code ([21-Deployment-Perf-Tooling.md](21-Deployment-Perf-Tooling.md)).
- **The test pyramid vs the "testing trophy"**: for typical service code, a heavier layer of integration tests around the HTTP boundary often catches more real defects per minute of maintenance than exhaustive unit tests over mock-heavy service classes — because the bugs are usually in wiring, serialization, and SQL translation, not in the arithmetic.

→ Deeper: [`../16-Testing/`](../31-Testing/README.md) · Related: [15-DI-Hosting-Config.md](15-DI-Hosting-Config.md), [17-EFCore.md](17-EFCore.md)
