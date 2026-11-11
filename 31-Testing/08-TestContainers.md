# Testcontainers

## What it is

Mocks and in-memory fakes can't reproduce the real behavior of a database, message broker, or cache — dialect-specific SQL, real constraints, actual broker semantics. **Testcontainers** (the `Testcontainers` .NET library) spins up **real dependencies in throwaway Docker containers** directly from your test code: a real PostgreSQL/SQL Server/Redis/RabbitMQ instance starts before the test, gets a dynamic connection string, and is destroyed afterward. This gives integration tests ([05-IntegrationTesting.md](05-IntegrationTesting.md)) **production-fidelity** without manual environment setup or shared test servers — the container's lifecycle is managed in code.

```csharp
public class OrderRepoTests : IAsyncLifetime {
    private readonly PostgreSqlContainer _db = new PostgreSqlBuilder()
        .WithImage("postgres:16")
        .Build();

    public async Task InitializeAsync() => await _db.StartAsync();   // start before tests
    public async Task DisposeAsync() => await _db.DisposeAsync();    // destroy after

    [Fact]
    public async Task Can_save_and_load_order() {
        var conn = _db.GetConnectionString();    // dynamic; points at the container
        // ... run migrations, exercise the real repository against a real PostgreSQL ...
    }
}
```

## Why it exists

In-memory fakes (EF Core InMemory, mocked repositories) behave differently from real databases: no SQL dialect, no constraints, no transactions, no real query translation. Tests pass and production fails. **Testcontainers** starts the *real* dependency (PostgreSQL, SQL Server, Redis, RabbitMQ, Kafka, Azurite…) in a throwaway Docker container from test code, so integration tests run against the same engine as production, and nothing has to be installed on developer machines or CI agents.

---

## Why real beats in-memory

The EF Core InMemory provider and hand-rolled fakes diverge from real databases in ways that hide bugs ([Ch19 §14](../19-EFCore/14-Testing.md)):

| Concern | In-memory fake | **Testcontainers (real DB)** |
|---|---|---|
| SQL dialect / raw SQL | not executed | **real** |
| Constraints (FK, unique, checks) | not enforced | **enforced** |
| Transactions / concurrency | simplified | **real** |
| Migrations | untested | **actually applied** |
| Provider-specific behavior (JSON columns, etc.) | absent | **present** |

For repositories, query-heavy code, migrations, and anything touching SQL specifics, a real containerized database catches bugs that in-memory tests pass right over. The cost is speed (containers take seconds to start) and a Docker requirement.

---

## Beyond databases

Testcontainers isn't just for databases — it has modules (or supports generic containers) for the whole dependency landscape, so integration tests can exercise real infrastructure ([Ch20](../20-DataAndCaching/README.md), [Ch24 Messaging](../24-Messaging/README.md)):

```csharp
var redis    = new RedisBuilder().Build();
var rabbit   = new RabbitMqBuilder().Build();
var kafka    = new KafkaBuilder().Build();
var mssql    = new MsSqlBuilder().Build();
var azurite  = new AzuriteBuilder().Build();      // Azure Storage emulator
// Generic container for anything with an image:
var custom   = new ContainerBuilder().WithImage("myorg/dep:tag").WithPortBinding(8080, true).Build();
```

This lets you test caching against **real Redis**, message handlers against **real RabbitMQ/Kafka**, and storage against an emulator — far higher fidelity than mocking the client. The container exposes the dynamic host/port to wire your code to it.

---

## Lifecycle and sharing

Containers are managed via xUnit's `IAsyncLifetime` ([01-xUnit.md](01-xUnit.md)) or fixtures:

- **Per-class** (`IAsyncLifetime` in the test class) — a fresh container per test class; clean isolation, but a container per class adds startup cost.
- **Shared** (collection fixture starting the container once) — one container across many test classes; much faster, but you must **reset state between tests** (truncate/respawn tables) to keep tests independent.

```csharp
[CollectionDefinition("db")]
public class DbCollection : ICollectionFixture<PostgresFixture> { }   // one container for the collection
```

Balance fidelity/isolation against startup cost: share the container (fast) and reset data per test (e.g., `Respawn` — [05-IntegrationTesting.md](05-IntegrationTesting.md)), rather than a new container per test.

---

## CI considerations

- **Docker must be available** on the CI runner (most CI providers support Docker-in-CI). Tests fail fast if Docker isn't present — gate or skip them where Docker is unavailable (e.g., a `[Trait]`/category to exclude on dev machines without Docker).
- **Startup time**: containers add seconds per image pull/start. Cache images on the runner, share containers across tests, and consider running the slower container-backed suite separately from fast unit tests (the test pyramid — [07-TestStrategy.md](07-TestStrategy.md)).
- **Resource cleanup**: Testcontainers uses a "Ryuk" reaper to clean up containers even if a test crashes — so orphaned containers don't pile up on CI.

---

## A complete xUnit fixture with PostgreSQL and Respawn

```csharp
// packages: Testcontainers.PostgreSql, Respawn, Npgsql.EntityFrameworkCore.PostgreSQL
public sealed class PostgresFixture : IAsyncLifetime
{
    private readonly PostgreSqlContainer _pg = new PostgreSqlBuilder()
        .WithImage("postgres:17-alpine")                 // pin the version you run in production
        .Build();
    private Respawner _respawner = null!;
    public string ConnectionString => _pg.GetConnectionString();

    public async ValueTask InitializeAsync()             // xUnit v3 signature (Task in v2)
    {
        await _pg.StartAsync();
        await using var db = CreateDb();
        await db.Database.MigrateAsync();                // real migrations, real schema
        await using var conn = new NpgsqlConnection(ConnectionString);
        await conn.OpenAsync();
        _respawner = await Respawner.CreateAsync(conn, new() { DbAdapter = DbAdapter.Postgres });
    }

    public ShopDbContext CreateDb() =>
        new(new DbContextOptionsBuilder<ShopDbContext>().UseNpgsql(ConnectionString).Options);

    public async Task ResetAsync()                       // fast data wipe between tests (keeps the schema)
    {
        await using var conn = new NpgsqlConnection(ConnectionString);
        await conn.OpenAsync();
        await _respawner.ResetAsync(conn);
    }

    public ValueTask DisposeAsync() => _pg.DisposeAsync();
}

[CollectionDefinition("db")] public sealed class DbCollection : ICollectionFixture<PostgresFixture>;

[Collection("db")]
public sealed class OrderRepositoryTests(PostgresFixture fx) : IAsyncLifetime
{
    public ValueTask InitializeAsync() => new(fx.ResetAsync());
    public ValueTask DisposeAsync() => ValueTask.CompletedTask;

    [Fact]
    public async Task Saves_and_loads_an_order()
    {
        await using var db = fx.CreateDb();
        db.Orders.Add(new OrderBuilder().Build());
        await db.SaveChangesAsync();
        Assert.Equal(1, await fx.CreateDb().Orders.CountAsync());
    }
}
```

## With `WebApplicationFactory`

Point the app at the container by overriding configuration (or the `DbContext` registration) in `WithWebHostBuilder`/`ConfigureTestServices`. Then every API integration test runs against real PostgreSQL ([05-IntegrationTesting.md](05-IntegrationTesting.md)).

## How cleanup works

Testcontainers starts a small **Ryuk** sidecar container that removes test containers even if the test process crashes. Keep it enabled in CI; disabling it leaks containers on build agents.

---

## Common bugs
### No Docker available

Testcontainers requires Docker. On machines/CI without it, the tests can't run — categorize them so they're skipped where Docker is absent, and ensure CI has Docker enabled.

### A container per test (slow)

Starting a fresh container for every test is very slow. **Share** one container (collection fixture) and **reset data** between tests instead.

### Forgetting to reset shared state

A shared container accumulates data across tests, causing order-dependence/pollution. Truncate/respawn between tests for independence.

### Pinning `latest` image tags

Using `:latest` makes tests non-reproducible (the image changes under you). Pin a specific version (`postgres:16`) so tests are deterministic.

### Treating container tests like unit tests in the pyramid

They're slow integration tests — don't run hundreds of them on every keystroke. Keep the fast unit-test layer broad and the container-backed layer focused ([07-TestStrategy.md](07-TestStrategy.md)).

---

## Performance notes

Starting a database container takes seconds, so **start once per collection** (fixture) and reset the data between tests (Respawn, transactions, or unique data per test), not a new container per test. Pre-pull images in CI, use slim/alpine images, and run container-based tests in a separate, parallel CI stage.

## When to use / when to avoid

- **Use** it for repository and data-access tests, API integration tests, and broker or cache integration, where engine behavior matters.
- **Avoid** it for pure logic (unit tests are faster), and where Docker isn't available in CI (then use a provisioned test database or a cloud emulator).

---

## Summary

- **Testcontainers** starts **real dependencies in throwaway Docker containers** from test code (managed via `IAsyncLifetime`/fixtures), giving integration tests **production fidelity** with no manual environment setup — the container is created and destroyed around the test.
- A **real database** catches what in-memory fakes miss: SQL dialect, **constraints**, transactions/concurrency, **migrations**, and provider-specific behavior — prefer it for repositories and query-heavy code ([Ch19 §14](../19-EFCore/14-Testing.md)).
- It covers the whole landscape — **Redis, RabbitMQ, Kafka, SQL Server/PostgreSQL, Azurite**, or any image — so caching/messaging/storage tests run against real infrastructure ([Ch20](../20-DataAndCaching/README.md), [Ch24](../24-Messaging/README.md)).
- **Share** a container (collection fixture) and **reset state** per test for speed + isolation; pin image versions; require **Docker** (gate tests where unavailable) and place the slower container suite appropriately in the **test pyramid** ([07-TestStrategy.md](07-TestStrategy.md)).

→ Next: [09-bUnit.md](09-bUnit.md)
