# The Options Pattern

## What it is

The Options pattern binds a configuration section to a **strongly typed class** and makes it **injectable**. You don't read stringly-typed `config["Worker:MaxRetries"]` all over the codebase. You bind once to a `WorkerOptions` POCO and inject that, which makes the setting typed, validated and testable. It is the recommended way to consume configuration (the model underneath is in [07-IConfiguration.md](07-IConfiguration.md)).

```csharp
// 1. The options class: a plain POCO whose properties match the config section
public class WorkerOptions
{
    public const string SectionName = "Worker";
    public int MaxRetries { get; set; } = 3;
    public TimeSpan Interval { get; set; } = TimeSpan.FromSeconds(30);
    public string QueueName { get; set; } = "";
}

// 2. Bind it to the "Worker" section (composition root)
builder.Services.Configure<WorkerOptions>(builder.Configuration.GetSection(WorkerOptions.SectionName));

// 3. Inject it
public class Worker(IOptions<WorkerOptions> options)
{
    private readonly WorkerOptions _opts = options.Value;   // typed access
    public async Task Run() { for (int i = 0; i < _opts.MaxRetries; i++) { /* ... */ } }
}
```

```json
{ "Worker": { "MaxRetries": 5, "Interval": "00:00:30", "QueueName": "orders" } }
```

## Why it exists

```csharp
// ✗ stringly-typed: the typo compiles, nothing validates it, reads are scattered, hard to test
var n = config.GetValue<int>("Worker:MaxReties");   // typo → silently returns the default 0

// ✓ typed, validated, testable, intent-revealing
public class Worker(IOptions<WorkerOptions> o) { private readonly int _retries = o.Value.MaxRetries; }

// Trivial to test, with no configuration plumbing:
var worker = new Worker(Options.Create(new WorkerOptions { MaxRetries = 5 }));
```

- **Type safety**: you use properties, not magic strings, so a typo is a compile error.
- **Validation**: constraints are enforced once, at startup ([12-OptionsValidation.md](12-OptionsValidation.md)).
- **Testability**: `Options.Create(...)` hands a service its settings without any configuration setup.
- **Encapsulation and the Interface Segregation Principle**: a service depends on *its* options class, not on the whole configuration tree.

---

## The three accessors

The key decision is *which accessor to inject*. They differ in lifetime and in how they handle reloads ([10-ConfigReload.md](10-ConfigReload.md)):

| Accessor | Lifetime | Reload behavior | Inject into |
|---|---|---|---|
| `IOptions<T>` | **singleton** | computed **once**, never changes | anything; config that's fixed at startup (the default) |
| `IOptionsSnapshot<T>` | **scoped** | recomputed **per scope/request** | scoped services (controllers, handlers) that want per-request values |
| `IOptionsMonitor<T>` | **singleton** | **live**: `CurrentValue` plus `OnChange` notifications | **singletons and background services** that need live reload |

```csharp
// IOptions<T>: singleton, value fixed at first access (the common case)
public class A(IOptions<WorkerOptions> o) { WorkerOptions Current => o.Value; }

// IOptionsSnapshot<T>: scoped, fresh per request (request-scoped services only)
public class B(IOptionsSnapshot<WorkerOptions> o) { WorkerOptions Current => o.Value; }

// IOptionsMonitor<T>: singleton, current value plus change callback
public sealed class C : IDisposable
{
    private readonly IOptionsMonitor<WorkerOptions> _monitor;
    private readonly IDisposable? _sub;
    public C(IOptionsMonitor<WorkerOptions> monitor)
    {
        _monitor = monitor;
        _sub = monitor.OnChange(updated => Reconfigure(updated));   // returns a subscription
    }
    void Use() { var v = _monitor.CurrentValue; }                  // always the latest
    void Reconfigure(WorkerOptions o) { /* ... */ }
    public void Dispose() => _sub?.Dispose();                      // unsubscribe
}
```

Rules of thumb:
- **`IOptions<T>`** is the default, for configuration read once at startup.
- **`IOptionsSnapshot<T>`** gives per-request values that reflect reloads, in **scoped** services only. **Never inject it into a singleton**: it's scoped, so that creates a captive dependency ([03-Lifetimes.md](03-Lifetimes.md)). Scope validation throws in Development.
- **`IOptionsMonitor<T>`** is for a **singleton** or **background service** that needs the current value and has to react to live reloads (`reloadOnChange` + `OnChange`). Dispose the `OnChange` subscription when the consumer is disposed.

---

## `OptionsBuilder`: the fluent configuration API

`AddOptions<T>()` returns an `OptionsBuilder<T>`. It chains binding, in-code configuration, validation and startup validation into one fluent call:

```csharp
builder.Services.AddOptions<WorkerOptions>()
    .Bind(builder.Configuration.GetSection("Worker"))          // or .BindConfiguration("Worker")
    .Configure(o => o.MaxRetries = Math.Max(o.MaxRetries, 1)) // adjust after binding
    .ValidateDataAnnotations()                                 // [Required], [Range], ...
    .Validate(o => o.Interval > TimeSpan.Zero, "Interval must be positive")
    .ValidateOnStart();                                        // fail at host startup, not on first use
```

`BindConfiguration("Worker")` binds against the app's `IConfiguration` from DI, so you don't need `builder.Configuration` in scope. That's handy inside reusable `AddMyFeature()` extension methods. `OptionsBuilder` is the modern, fuller alternative to `Configure<T>(section)`, especially when you need validation.

---

## Configuration that depends on other services

Options can be configured using **other DI services**. For example, a value can be computed from the environment or from another service:

```csharp
builder.Services.AddOptions<CacheOptions>()
    .Configure<IHostEnvironment>((o, env) =>
        o.Directory = Path.Combine(env.ContentRootPath, "cache"))
    .Configure<TimeProvider>((o, time) => o.StartTime = time.GetUtcNow());
```

`Configure<TDep1, …>((options, dep) => …)` injects up to five services into the configuration step.

For more complex logic, implement **`IConfigureOptions<T>`** (or `IConfigureNamedOptions<T>`, or `IPostConfigureOptions<T>`) as a class and register it. Its dependencies come through ordinary constructor injection:

```csharp
public sealed class ConfigureCache(IHostEnvironment env) : IConfigureOptions<CacheOptions>
{
    public void Configure(CacheOptions o) => o.Directory = Path.Combine(env.ContentRootPath, "cache");
}
builder.Services.AddSingleton<IConfigureOptions<CacheOptions>, ConfigureCache>();
```

This is how libraries such as ASP.NET Core configure their own options.

---

## Post-configuration and ordering

```csharp
services.Configure<WorkerOptions>(config.GetSection("Worker"));                    // 1. bind
services.Configure<WorkerOptions>(o => o.MaxRetries = Math.Max(o.MaxRetries, 1));  // 2. adjust
services.PostConfigure<WorkerOptions>(o => o.QueueName ??= "default");              // 3. always last
```

When options are built, the **options factory** runs:
1. every `IConfigureOptions<T>` in **registration order**,
2. then every `IPostConfigureOptions<T>`,
3. then every `IValidateOptions<T>`.

Use `PostConfigure` for final normalization and defaults that have to win no matter what registered before. For example: "if no source set a queue name, use `default`."

---

## Named options

When you need **several instances** of the same options type, for example per tenant or per endpoint:

```csharp
builder.Services.Configure<EndpointOptions>("primary", config.GetSection("Endpoints:Primary"));
builder.Services.Configure<EndpointOptions>("replica", config.GetSection("Endpoints:Replica"));

public class Service(IOptionsMonitor<EndpointOptions> monitor)
{
    void Use()
    {
        var primary = monitor.Get("primary");   // retrieve by name
        var replica = monitor.Get("replica");
    }
}
```

`IOptionsMonitor.Get(name)` and `IOptionsSnapshot.Get(name)` return a named instance. `IOptions<T>` only exposes the **default** (unnamed) instance, whose name is `Options.DefaultName`, the empty string. `ConfigureAll<T>` applies to every name. `HttpClientFactory` uses named options internally for named clients.

---

## Records and immutability

The binder needs a way to set values. It supports:
- mutable POCOs with a public parameterless constructor and settable properties (classic),
- `init`-only properties, and
- (since .NET 7) types with a **single public parameterized constructor**, including positional `record`s, whose parameters are matched by name.

Mutable classes are still the most predictable choice for options, especially with `PostConfigure`, which mutates the instance.

---

## Common bugs

### `IOptionsSnapshot` in a singleton

It's scoped, so injecting it into a singleton is a captive dependency. Use `IOptionsMonitor` in singletons and background services.

### Expecting `IOptions<T>` to reload

`IOptions<T>.Value` is computed once and never updates, even with `reloadOnChange`. For live config use `IOptionsMonitor<T>.CurrentValue`, or `IOptionsSnapshot<T>` per request.

### Caching `.Value` / `CurrentValue` in a field of a long-lived object

`_opts = monitor.CurrentValue` in a constructor freezes the value and defeats live reload. Read `CurrentValue` at the point of use.

### Property names not matching config keys

Binding is by name (case-insensitive), and a mismatch silently leaves the default. Validate at startup ([12-OptionsValidation.md](12-OptionsValidation.md)).

### No validation means bad config fails silently

An unset or invalid value silently falls back to the default. Add `.ValidateDataAnnotations().ValidateOnStart()`.

### Capturing a scoped service in `Configure<TDep>`

The dependency is resolved when the options are built. For `IOptions<T>` that happens from the root provider, so a scoped dependency there is a captive dependency.

### Forgetting to dispose an `OnChange` subscription

The monitor keeps a reference to your callback. Short-lived objects that subscribe without unsubscribing leak.

---

## Performance notes

- `IOptions<T>` is the cheapest: one bind for the life of the app.
- `IOptionsSnapshot<T>` rebinds the section **on every scope** (every request). With large sections and high request rates it shows up in profiles. Prefer `IOptionsMonitor<T>`, whose values are cached and rebuilt only when the configuration changes.
- Enable the configuration binding source generator for AOT/trimmed apps and faster startup ([07-IConfiguration.md](07-IConfiguration.md)).

## When to use / when to avoid

- **Use** it for any group of related settings a service consumes. One options class per feature or section.
- **Avoid** one giant `AppSettings` class injected everywhere, because it defeats encapsulation. Don't use options for values that change per call either; those are parameters.

---

## Summary

- The **Options pattern** binds a config section to a typed POCO (`Configure<T>` / `AddOptions<T>().Bind(...)`) and injects it: typed, validated, testable. **Prefer it to raw `IConfiguration`.**
- Pick the accessor: **`IOptions<T>`** (singleton, read once, the default), **`IOptionsSnapshot<T>`** (scoped, per request, reflects reloads), **`IOptionsMonitor<T>`** (singleton, live `CurrentValue` + `OnChange`). **Never inject `IOptionsSnapshot` into a singleton.**
- **`OptionsBuilder`** chains bind, configure, validate and `ValidateOnStart`. **`Configure<TDep>`** and **`IConfigureOptions<T>`** configure options from other services. **`PostConfigure`** runs last.
- Build order: Configure (in registration order), then PostConfigure, then Validate.
- **Named options** carry several configurations of one type (`monitor.Get("name")`).
- **Validate at startup**: [12-OptionsValidation.md](12-OptionsValidation.md).

→ Next: [12-OptionsValidation.md](12-OptionsValidation.md)
