# Chapter 17 — Hosting, DI & Configuration — Coding Problems

Build the application backbone: a host, registrations with correct lifetimes, layered config, the Options pattern with validation, and a background worker that uses scoped services correctly.

---

## Problem 1: A complete console worker

Build a worker host with logging, config, DI, and a `BackgroundService`.

<details><summary>Solution</summary>

```csharp
var builder = Host.CreateApplicationBuilder(args);
builder.Services.Configure<WorkerOptions>(builder.Configuration.GetSection("Worker"));
builder.Services.AddSingleton<IProcessor, Processor>();
builder.Services.AddHostedService<PollingWorker>();

var host = builder.Build();
await host.RunAsync();

public class PollingWorker(IProcessor processor, IOptions<WorkerOptions> options,
    ILogger<PollingWorker> logger) : BackgroundService {
    protected override async Task ExecuteAsync(CancellationToken ct) {
        using var timer = new PeriodicTimer(options.Value.Interval);
        while (await timer.WaitForNextTickAsync(ct)) {
            try { await processor.RunOnceAsync(ct); }
            catch (Exception ex) { logger.LogError(ex, "iteration failed"); }   // don't let one failure kill the host
        }
    }
}

public class WorkerOptions { public TimeSpan Interval { get; set; } = TimeSpan.FromSeconds(30); }
```

`PeriodicTimer` prevents overlapping ticks; the try/catch keeps a single iteration's failure from stopping the host; `stoppingToken` ensures graceful shutdown.

</details>

---

## Problem 2: Register services with correct lifetimes

Given a stateless clock, a per-request `DbContext`-like unit of work, and a thread-safe singleton cache, register them correctly.

<details><summary>Solution</summary>

```csharp
services.AddSingleton<IClock, SystemClock>();          // stateless + thread-safe → singleton
services.AddScoped<IUnitOfWork, EfUnitOfWork>();        // per-request state → scoped
services.AddSingleton<ICache, ConcurrentCache>();       // shared, THREAD-SAFE → singleton

// The singleton cache MUST be thread-safe (accessed concurrently):
public class ConcurrentCache : ICache {
    private readonly ConcurrentDictionary<string, object> _store = new();
    public object? Get(string k) => _store.GetValueOrDefault(k);
    public void Set(string k, object v) => _store[k] = v;
}
```

Stateless+thread-safe → Singleton (cheapest). Per-request state → Scoped. A singleton cache must use a concurrent collection (it's hit by many threads). ([03-Lifetimes.md](03-Lifetimes.md).)

</details>

---

## Problem 3: Spot and fix a captive dependency

This throws "Cannot consume scoped service from singleton." Fix it.

```csharp
services.AddScoped<AppDbContext>();
services.AddSingleton<ReportCache>();   // ReportCache(AppDbContext db) — BUG
```

<details><summary>Solution</summary>

```csharp
// ReportCache is a singleton that needs the scoped DbContext per operation.
// Inject IServiceScopeFactory and create a scope per use:
public class ReportCache(IServiceScopeFactory scopeFactory) {
    public async Task<Report> BuildAsync(int id) {
        await using var scope = scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();   // scoped, correct
        return await BuildFromAsync(db, id);
        // scope disposed → db disposed
    }
}
services.AddScoped<AppDbContext>();
services.AddSingleton<ReportCache>();
```

A singleton can't hold a scoped `DbContext` (not thread-safe, wrong lifetime). Create a scope per operation and resolve the scoped service from it. ([03-Lifetimes.md](03-Lifetimes.md).)

</details>

---

## Problem 4: Open generic repository

Register a generic repository once for all entities, then override one entity's repo.

<details><summary>Solution</summary>

```csharp
public interface IRepository<T> where T : class { T? Get(int id); }
public class EfRepository<T>(AppDbContext db) : IRepository<T> where T : class {
    public T? Get(int id) => db.Set<T>().Find(id);
}
public class AuditLogRepository(AppDbContext db) : IRepository<AuditLog> {
    public AuditLog? Get(int id) => /* custom: maybe read-replica */;
}

services.AddScoped(typeof(IRepository<>), typeof(EfRepository<>));   // default for all T
services.AddScoped<IRepository<AuditLog>, AuditLogRepository>();      // override for AuditLog

// IRepository<Order> → EfRepository<Order>;  IRepository<AuditLog> → AuditLogRepository
```

One open registration covers every entity; a closed registration special-cases `AuditLog`. ([04-OpenGenericsInDI.md](04-OpenGenericsInDI.md).)

</details>

---

## Problem 5: Keyed services dispatcher

Register email/SMS/push notifiers and dispatch by a runtime channel string.

<details><summary>Solution</summary>

```csharp
services.AddKeyedSingleton<INotifier, EmailNotifier>("email");
services.AddKeyedSingleton<INotifier, SmsNotifier>("sms");
services.AddKeyedSingleton<INotifier, PushNotifier>("push");

public class NotificationDispatcher(IServiceProvider services) {
    public Task SendAsync(string channel, Message msg) {
        var notifier = services.GetRequiredKeyedService<INotifier>(channel);  // by runtime key
        return notifier.SendAsync(msg);
    }
}

// For a compile-time-known channel, inject directly:
public class WelcomeService([FromKeyedServices("email")] INotifier email) { }
```

Keyed services select one of N variants by name. Resolving by a *runtime* key in a focused dispatcher is fine; for a fixed key use `[FromKeyedServices]`. ([05-Keyed.md](05-Keyed.md).)

</details>

---

## Problem 6: Decorate a repository with caching + logging

Wrap a SQL repository so calls are logged and reads are cached, without touching the SQL class.

<details><summary>Solution</summary>

```csharp
// (using Scrutor)
services.AddScoped<IProductRepository, SqlProductRepository>();
services.Decorate<IProductRepository, CachingProductRepository>();
services.Decorate<IProductRepository, LoggingProductRepository>();
// Resolution: Logging( Caching( Sql ) ) — logs every call, cache misses hit SQL

public class CachingProductRepository(IProductRepository inner, IMemoryCache cache) : IProductRepository {
    public Product? Get(int id) => cache.GetOrCreate(id, _ => inner.Get(id));
}
public class LoggingProductRepository(IProductRepository inner, ILogger<IProductRepository> log) : IProductRepository {
    public Product? Get(int id) { log.LogDebug("Get {Id}", id); return inner.Get(id); }
}
```

Order matters: last `Decorate` is outermost. Here Logging wraps Caching wraps Sql (logs all calls). Reverse the two `Decorate` calls to log only cache misses. ([06-Decorate.md](06-Decorate.md).)

</details>

---

## Problem 7: Layer configuration from multiple sources

Set up config so an env var overrides appsettings, with a typed connection string.

<details><summary>Solution</summary>

```csharp
var builder = Host.CreateApplicationBuilder(args);
// Defaults already loaded: appsettings.json → appsettings.{Env}.json → user-secrets → env → args
builder.Configuration.AddJsonFile("custom.json", optional: true, reloadOnChange: true);

var cs = builder.Configuration.GetConnectionString("Default");
// appsettings.json: { "ConnectionStrings": { "Default": "Server=localhost;..." } }
// Override in production via env var:
//   export ConnectionStrings__Default="Server=prod;..."   (note __ for hierarchy)
```

Later providers win, so the env var overrides the JSON. `__` is the env-var hierarchy separator. Secrets come from env/Key Vault, never `appsettings.json`. ([07-IConfiguration.md](07-IConfiguration.md).)

</details>

---

## Problem 8: Options pattern with startup validation

Bind SMTP settings, validate them, and fail at startup if misconfigured.

<details><summary>Solution</summary>

```csharp
public class SmtpOptions {
    [Required] public string Host { get; set; } = "";
    [Range(1, 65535)] public int Port { get; set; }
    [Required, EmailAddress] public string From { get; set; } = "";
}

builder.Services.AddOptions<SmtpOptions>()
    .Bind(builder.Configuration.GetSection("Smtp"))
    .ValidateDataAnnotations()
    .Validate(o => o.Port != 25 || !o.UseSsl, "Port 25 with SSL is suspicious")
    .ValidateOnStart();                          // ← host refuses to start if invalid

public class EmailSender(IOptions<SmtpOptions> options) {
    private readonly SmtpOptions _o = options.Value;   // typed, validated
}
```

`ValidateOnStart()` turns bad config into a clear startup failure (caught by CI/health checks) instead of a cryptic runtime error. ([11-Options.md](11-Options.md), [12-OptionsValidation.md](12-OptionsValidation.md).)

</details>

---

## Problem 9: Live-reloading options in a singleton

A singleton background service must pick up config changes at runtime. Which accessor, and how?

<details><summary>Solution</summary>

```csharp
builder.Configuration.AddJsonFile("appsettings.json", optional: false, reloadOnChange: true);
builder.Services.Configure<PollingOptions>(builder.Configuration.GetSection("Polling"));

public class PollingWorker(IOptionsMonitor<PollingOptions> monitor, ILogger<PollingWorker> log)
    : BackgroundService {
    protected override async Task ExecuteAsync(CancellationToken ct) {
        monitor.OnChange(o => log.LogInformation("config reloaded: interval={Interval}", o.Interval));
        while (!ct.IsCancellationRequested) {
            var interval = monitor.CurrentValue.Interval;   // always the latest value
            await Task.Delay(interval, ct);
            await PollAsync(ct);
        }
    }
}
```

`IOptionsMonitor<T>` (singleton, live `CurrentValue` + `OnChange`) is correct for a singleton/background service. `IOptionsSnapshot<T>` would be a captive dependency (it's scoped); `IOptions<T>` never reloads. ([11-Options.md](11-Options.md).)

</details>

---

## Problem 10: Structured logging with scope and source-gen

Log an operation with correlation context and an allocation-free hot-path message.

<details><summary>Solution</summary>

```csharp
public partial class OrderService(ILogger<OrderService> logger) {
    [LoggerMessage(Level = LogLevel.Information, Message = "Order {OrderId} placed for {Amount}")]
    private partial void LogOrderPlaced(int orderId, decimal amount);   // source-gen, no boxing

    public async Task PlaceAsync(Order order, string tenantId) {
        using (logger.BeginScope("Order {OrderId} for tenant {TenantId}", order.Id, tenantId)) {
            logger.LogInformation("validating");          // carries OrderId + TenantId
            await ValidateAsync(order);
            await SaveAsync(order);
            LogOrderPlaced(order.Id, order.Total);          // hot-path, structured, allocation-free
        }
    }
}
```

`BeginScope` attaches correlation context to all logs in the operation (flows across awaits); `[LoggerMessage]` gives a fast, structured, AOT-friendly log call. Message templates (not interpolation) keep fields queryable. ([14-LoggingPrimer.md](14-LoggingPrimer.md).)

</details>

---

## Configuration & Options in depth

---

## Problem 11: Bind a section to a typed options class

Given `appsettings.json` with a `"Smtp"` section (`Host`, `Port`, `FromAddress`), bind it to a `SmtpOptions` POCO and inject it into a service.

<details>
<summary>Solution</summary>

```csharp
public class SmtpOptions {
    public string Host { get; set; } = "";
    public int Port { get; set; } = 25;
    public string FromAddress { get; set; } = "";
}

builder.Services.Configure<SmtpOptions>(builder.Configuration.GetSection("Smtp"));

public class EmailSender(IOptions<SmtpOptions> options) {
    private readonly SmtpOptions _opts = options.Value;
    public void Send() { /* use _opts.Host, _opts.Port, ... */ }
}
```

Key points: mutable properties + parameterless ctor (binding requires them); `IOptions<T>` for fixed config; `GetSection` names must match the JSON key.
</details>

---

## Problem 12: Override a nested value via environment variable

The deployed app must override `Smtp:Port` to `587` using an environment variable, without changing any file. What env var do you set?

<details>
<summary>Solution</summary>

```bash
# Use __ (double underscore) as the section separator:
Smtp__Port=587
```

The environment variable provider translates `__` → `:`. It's added after the JSON files in the default order, so it wins. (`:` works on some platforms but `__` is portable.)
</details>

---

## Problem 13: Live config in a singleton

A singleton `RateLimiter` must pick up changes to `appsettings.json` (`reloadOnChange: true`) without a restart. Which accessor, and why not the others?

<details>
<summary>Solution</summary>

```csharp
public class RateLimiter {
    private readonly IOptionsMonitor<LimiterOptions> _monitor;
    public RateLimiter(IOptionsMonitor<LimiterOptions> monitor) {
        _monitor = monitor;
        monitor.OnChange(o => Console.WriteLine($"Reloaded: {o.PermitsPerSecond}"));
    }
    public int Permits => _monitor.CurrentValue.PermitsPerSecond;  // live
}
```

`IOptionsMonitor<T>` is a singleton with a live `CurrentValue` + `OnChange`. `IOptions<T>` reads once (won't reload). `IOptionsSnapshot<T>` is **scoped** — injecting it into a singleton is a captive dependency.
</details>

---

## Problem 14: Validate options at startup

`RetryOptions` requires `MaxAttempts >= 1` and `BaseDelay < MaxDelay`. Configure validation so a bad value crashes the app at startup, not at first use.

<details>
<summary>Solution</summary>

```csharp
builder.Services.AddOptions<RetryOptions>()
    .Bind(builder.Configuration.GetSection("Retry"))
    .Validate(o => o.MaxAttempts >= 1, "MaxAttempts must be >= 1.")
    .Validate(o => o.BaseDelay < o.MaxDelay, "BaseDelay must be < MaxDelay.")
    .ValidateOnStart();   // <-- forces eager validation at boot
```

Without `ValidateOnStart()`, validation runs lazily on first `.Value` — the bug surfaces in production. `.Validate` handles the cross-field rule that DataAnnotations can't.
</details>

---

## Problem 15: DataAnnotations validation

Rewrite Problem 4's presence/range checks using DataAnnotations attributes instead of predicates.

<details>
<summary>Solution</summary>

```csharp
public class RetryOptions {
    [Range(1, 10)] public int MaxAttempts { get; set; }
    [Required] public string Endpoint { get; set; } = "";
}

builder.Services.AddOptions<RetryOptions>()
    .Bind(config.GetSection("Retry"))
    .ValidateDataAnnotations()
    .ValidateOnStart();
```

Attributes cover presence/range/format declaratively. Cross-field rules (`BaseDelay < MaxDelay`) still need `.Validate(...)` or `IValidateOptions<T>`.
</details>

---

## Problem 16: `IValidateOptions<T>` with multiple failures

Write a validator that reports *all* problems with `SmtpOptions` at once (empty host, bad port, SSL-on-port-25), as a DI service.

<details>
<summary>Solution</summary>

```csharp
public sealed class SmtpOptionsValidator : IValidateOptions<SmtpOptions> {
    public ValidateOptionsResult Validate(string? name, SmtpOptions o) {
        var failures = new List<string>();
        if (string.IsNullOrWhiteSpace(o.Host)) failures.Add("Smtp:Host is required.");
        if (o.Port is < 1 or > 65535)          failures.Add($"Smtp:Port {o.Port} out of range.");
        if (o.UseSsl && o.Port == 25)          failures.Add("Port 25 incompatible with SSL.");
        return failures.Count > 0 ? ValidateOptionsResult.Fail(failures) : ValidateOptionsResult.Success;
    }
}
builder.Services.AddSingleton<IValidateOptions<SmtpOptions>, SmtpOptionsValidator>();
builder.Services.AddOptions<SmtpOptions>().Bind(config.GetSection("Smtp")).ValidateOnStart();
```

`IValidateOptions<T>` collects all failures (not just the first), can inject dependencies, and handles named options via `name`.
</details>

---

## Problem 17: Named options for two endpoints

Configure two `EndpointOptions` instances — `"primary"` and `"replica"` — from different config sections, and resolve both in a service.

<details>
<summary>Solution</summary>

```csharp
builder.Services.Configure<EndpointOptions>("primary", config.GetSection("Endpoints:Primary"));
builder.Services.Configure<EndpointOptions>("replica", config.GetSection("Endpoints:Replica"));

public class Router(IOptionsMonitor<EndpointOptions> monitor) {
    public string Primary => monitor.Get("primary").Url;
    public string Replica => monitor.Get("replica").Url;
}
```

Named options let one type carry several configurations; retrieve with `Get(name)` on `IOptionsMonitor`/`IOptionsSnapshot`.
</details>

---

## Problem 18: Options that depend on a service

Configure `CacheOptions.Directory` to be `{ContentRoot}/cache`, computed from `IHostEnvironment`.

<details>
<summary>Solution</summary>

```csharp
builder.Services.AddOptions<CacheOptions>()
    .Configure<IHostEnvironment>((o, env) =>
        o.Directory = Path.Combine(env.ContentRootPath, "cache"));
```

`Configure<TDep>((opts, dep) => ...)` injects DI services into the configuration step (up to 5 deps) — for values computed from runtime services rather than static config.
</details>

---

## Problem 19: Write a custom configuration provider

Implement a minimal in-memory-backed provider that loads key/value pairs from a `Dictionary` (simulating a custom source), wired via `IConfigurationSource`.

<details>
<summary>Solution</summary>

```csharp
public class DictionarySource(IDictionary<string, string?> data) : IConfigurationSource {
    public IConfigurationProvider Build(IConfigurationBuilder builder) => new DictionaryProvider(data);
}
public class DictionaryProvider(IDictionary<string, string?> data) : ConfigurationProvider {
    private readonly IDictionary<string, string?> _data = data;
    public override void Load() => Data = new Dictionary<string, string?>(_data, StringComparer.OrdinalIgnoreCase);
}

// Usage:
builder.Configuration.Add(new DictionarySource(new Dictionary<string, string?> {
    ["Feature:Enabled"] = "true"
}));
```

A provider populates the flat `Data` dictionary; deriving from `ConfigurationProvider` gives you `Data`, change-token support, and reload hooks for free. For a real source (DB, remote service), load in `Load()` and optionally watch for changes.
</details>

---

## Problem 20: React to reload with `IChangeToken`

Register a callback that runs whenever configuration reloads (e.g., to log it). Use the configuration reload token directly.

<details>
<summary>Solution</summary>

```csharp
ChangeToken.OnChange(
    () => builder.Configuration.GetReloadToken(),   // produce a fresh token each cycle
    () => Console.WriteLine("Configuration reloaded"));
```

`GetReloadToken()` returns the current `IChangeToken`; `ChangeToken.OnChange` re-registers automatically after each fire (tokens are one-shot). This is the same plumbing `IOptionsMonitor` uses to recompute `CurrentValue`.
</details>

---

## Problem 21: Add User Secrets and read a secret

Set up User Secrets for local dev and read a `Smtp:Password` secret, ensuring it's never committed.

<details>
<summary>Solution</summary>

```bash
dotnet user-secrets init                              # adds UserSecretsId to .csproj (safe to commit)
dotnet user-secrets set "Smtp:Password" "s3cr3t"      # stored in user profile, NOT the repo
```

```csharp
// Auto-loaded in Development; read like any config:
var pwd = builder.Configuration["Smtp:Password"];
```

The `UserSecretsId` (a GUID/folder name) is committed; the actual `secrets.json` lives in your user profile and can't be committed. Dev-only, not encrypted.
</details>

---

## Problem 22: Wire Azure Key Vault with managed identity

Load production secrets from Key Vault with no secret stored in the app, using the same code that works locally.

<details>
<summary>Solution</summary>

```csharp
var vaultUri = new Uri($"https://{builder.Configuration["KeyVaultName"]}.vault.azure.net/");
builder.Configuration.AddAzureKeyVault(vaultUri, new DefaultAzureCredential());

// Secret "Smtp--Password" in the vault → config key "Smtp:Password":
var pwd = builder.Configuration["Smtp:Password"];
```

`DefaultAzureCredential` uses the app's **managed identity** in production (zero secrets) and falls back to your Azure CLI / Visual Studio login locally — same code both places. Vault secret names use `--` for the `:` separator.
</details>

---

## Problem 23: Spot the captive-dependency bug

```csharp
public class MetricsReporter {                       // registered as Singleton
    public MetricsReporter(IOptionsSnapshot<ReportOptions> opt) { ... }
}
```

What's wrong, and how do you fix it?

<details>
<summary>Solution</summary>

`IOptionsSnapshot<T>` is **scoped**; injecting it into a **singleton** captures one scope's instance for the singleton's lifetime — a captive dependency (and it won't reflect per-request/reload as intended). Fix: inject `IOptionsMonitor<ReportOptions>` and read `.CurrentValue` (live, singleton-safe). Use `IOptionsSnapshot` only in scoped services.
</details>

---

## Problem 24: `PostConfigure` for a guaranteed default

Multiple sources may set `WorkerOptions.QueueName`. Ensure that if *none* set it, it defaults to `"default"` — after all other configuration has run.

<details>
<summary>Solution</summary>

```csharp
builder.Services.Configure<WorkerOptions>(config.GetSection("Worker"));   // binds from config
builder.Services.PostConfigure<WorkerOptions>(o => o.QueueName ??= "default");  // runs LAST
```

`Configure` actions run in registration order; `PostConfigure` runs after all of them — the right place for final normalization/defaults that must win regardless of source order.
</details>

---

## Problem 25: Test a service with `Options.Create`

Unit-test `EmailSender` (from Problem 1) without any configuration files or DI container.

<details>
<summary>Solution</summary>

```csharp
[Fact]
public void Sends_using_configured_host() {
    var opts = Options.Create(new SmtpOptions { Host = "smtp.test", Port = 587 });
    var sender = new EmailSender(opts);   // no config plumbing needed
    // assert behavior...
}
```

`Options.Create(value)` wraps a POCO in `IOptions<T>` for tests — one of the main reasons the Options pattern is preferred over raw `IConfiguration` reads: it's trivially testable.
</details>

---

You can now stand up a production-shaped host: correct lifetimes, scope-per-work-item for scoped services, open generics and keyed services, decoration, layered config, validated typed options, and structured logging. This backbone underlies every chapter that follows.

→ Back to [Chapter 17 README](README.md) · Next chapter: [Chapter 18 — ASP.NET Core](../18-AspNetCore/README.md)
