# Microsoft.Extensions.Resilience

## What it is

`Microsoft.Extensions.Resilience` is Microsoft's resilience layer built **on Polly v8**, integrated with dependency injection, configuration, and telemetry. It provides the **named pipeline** registration ([02-Polly.md](02-Polly.md)) and the **standard resilience handler** for HTTP ([Ch22 §09](09-HttpResilience.md)). Think of it as "Polly, wired into the .NET host" — the recommended way to apply resilience in modern apps.

```csharp
// Register a named pipeline (DI-integrated, configurable, telemetry-enabled)
builder.Services.AddResiliencePipeline("orders", (builder, context) => {
    builder
        .AddRetry(new RetryStrategyOptions { MaxRetryAttempts = 3, UseJitter = true })
        .AddCircuitBreaker(new CircuitBreakerStrategyOptions { FailureRatio = 0.5 })
        .AddTimeout(TimeSpan.FromSeconds(10));
});

// Resolve and use it
public class OrderService(ResiliencePipelineProvider<string> provider) {
    public Task<Order> GetAsync(int id, CancellationToken ct) =>
        provider.GetPipeline("orders").ExecuteAsync(t => FetchAsync(id, t), ct);
}
```

## Why it exists

Polly v8 provides the strategies, but applications also need them **wired into DI**, **configured from settings**, **observable** through metrics and logs, and **reusable** by name across services. `Microsoft.Extensions.Resilience` and `Microsoft.Extensions.Http.Resilience` add exactly that integration layer, so resilience is configured once in the composition root rather than hand-built at every call site.

---

## What it adds over raw Polly

| | Raw Polly | Microsoft.Extensions.Resilience |
|---|---|---|
| Pipeline registration | manual instance | **DI-registered, named** (`AddResiliencePipeline`) |
| Configuration | code | bind from `IConfiguration` / options |
| Telemetry | callbacks | **built-in** metrics + traces (OpenTelemetry-ready) |
| HTTP integration | manual handler | **`AddStandardResilienceHandler`** |
| Strategy reuse | manual | named, shared (with shared circuit state) |

It's the same Polly strategies, but managed by the host: pipelines are named/reusable, configurable via options, and emit telemetry automatically ([Ch26](../26-Observability/README.md)). For a modern .NET app, use this rather than constructing Polly pipelines by hand — you get DI, config, and observability for free.

---

## The standard resilience handler (HTTP)

For `HttpClient`, the package's headline feature is the pre-configured handler ([Ch22 §09](09-HttpResilience.md)):

```csharp
builder.Services.AddHttpClient<ApiClient>()
    .AddStandardResilienceHandler();   // total timeout → retry → circuit breaker → per-attempt timeout
```

This is a Microsoft.Extensions.Resilience pipeline tuned for HTTP with sensible defaults, applied as a `DelegatingHandler`. It's the recommended one-liner for outbound HTTP resilience. Customize via options if needed.

---

## Configuration-bound resilience

Pipeline settings can come from configuration, so you tune resilience without recompiling:

```json
// appsettings.json
{ "Resilience": { "Retry": { "MaxRetryAttempts": 5 }, "CircuitBreaker": { "FailureRatio": 0.3 } } }
```

```csharp
builder.Services.AddResiliencePipeline("orders", (builder, context) => {
    var options = context.GetOptions<MyResilienceOptions>("Resilience");   // bound from config
    builder.AddRetry(new RetryStrategyOptions { MaxRetryAttempts = options.Retry.MaxRetryAttempts });
});
```

Binding resilience parameters to configuration ([Ch17 §07](../17-HostingDIConfig/07-IConfiguration.md)) lets you adjust retry counts, timeouts, and breaker thresholds per environment (more aggressive in dev, conservative in prod) without code changes — and validate them at startup ([Ch17 §12](../17-HostingDIConfig/12-OptionsValidation.md)).

---

## Telemetry integration

The package emits resilience **metrics and traces** automatically (via the `Meter`/`ActivitySource` primitives — [Ch14 §03](../14-BCL/03-Diagnostics.md)): retry counts, circuit-breaker state changes, execution durations, timeouts. With OpenTelemetry configured ([Ch26](../26-Observability/README.md)), these flow to your dashboards — so you can see retry spikes (a struggling dependency) and circuit-breaker trips (an outage) without manual instrumentation. This built-in observability is a major reason to use the DI-integrated package over hand-rolled Polly.

---

## Named pipelines, injected where needed

```csharp
builder.Services.AddResiliencePipeline("db-read", (pipeline, context) =>
{
    pipeline.AddRetry(new RetryStrategyOptions
            {
                ShouldHandle = new PredicateBuilder().Handle<TimeoutException>().Handle<SqlException>(e => e.IsTransient),
                MaxRetryAttempts = 3, BackoffType = DelayBackoffType.Exponential, UseJitter = true,
            })
            .AddTimeout(TimeSpan.FromSeconds(2));
});

// Resolve by name: via the provider, or as a keyed service
public sealed class ProductReader(ResiliencePipelineProvider<string> pipelines, ShopDbContext db)
{
    private readonly ResiliencePipeline _pipeline = pipelines.GetPipeline("db-read");
    public ValueTask<Product?> GetAsync(int id, CancellationToken ct) =>
        _pipeline.ExecuteAsync(async t => await db.Products.FindAsync([id], t), ct);
}
// or: public sealed class X([FromKeyedServices("db-read")] ResiliencePipeline pipeline) { ... }
```

## Configuration-bound and reloadable

```csharp
builder.Services.Configure<RetryStrategyOptions>("db-read-retry", builder.Configuration.GetSection("Resilience:DbRead:Retry"));
builder.Services.AddResiliencePipeline("db-read", (pipeline, context) =>
{
    context.EnableReloads<RetryStrategyOptions>("db-read-retry");            // rebuild when config changes
    pipeline.AddRetry(context.GetOptions<RetryStrategyOptions>("db-read-retry"));
});
```

Retry counts and timeouts can then be tuned per environment, or during an incident, without a redeploy ([17-HostingDIConfig/10-ConfigReload.md](../17-HostingDIConfig/10-ConfigReload.md)).

## Telemetry you get for free

Polly v8 emits **metrics** (resilience events such as retries, circuit state changes and timeouts, tagged by pipeline and strategy) through `System.Diagnostics.Metrics`, plus **logs** through `ILogger`. Export them with OpenTelemetry and build dashboards and alerts for "retry rate per dependency" and "circuit open". These are the earliest warning signs of a dependency in trouble ([26-Observability/05-Metrics.md](../26-Observability/05-Metrics.md)).

---

## Common bugs
### Hand-building Polly when the package fits

For HTTP, use `AddStandardResilienceHandler`; for named reusable pipelines, use `AddResiliencePipeline`. Hand-constructing pipelines loses DI, config-binding, and telemetry.

### Per-call pipeline construction

Resolve named pipelines from `ResiliencePipelineProvider` (built once, shared); building per call wastes work and resets circuit-breaker state (which must persist across calls — [05-CircuitBreaker.md](05-CircuitBreaker.md)).

### Ignoring the emitted telemetry

The package emits resilience metrics/traces for free — wire up OpenTelemetry to actually see them ([Ch26](../26-Observability/README.md)), or you're blind to retry storms / open circuits.

### Not validating config-bound options

Resilience parameters from config (retry counts, timeouts) should be validated at startup ([Ch17 §12](../17-HostingDIConfig/12-OptionsValidation.md)) so a bad value fails fast, not at runtime.

---

## Performance notes

Pipelines are built once and cached by name, and executing one adds negligible overhead (Polly v8 is allocation-conscious, and the `ValueTask`-based APIs avoid allocations on the success path). Don't build pipelines per call.

## When to use / when to avoid

- **Use** named DI pipelines for non-HTTP dependencies (databases, caches, SDK calls), and `AddStandardResilienceHandler` for `HttpClient` ([09-HttpResilience.md](09-HttpResilience.md)).
- **Avoid** inline `new ResiliencePipelineBuilder()` in hot code paths, and duplicating resilience that a client SDK already provides (many Azure SDKs retry internally; tune them instead).

---

## Summary

- **`Microsoft.Extensions.Resilience`** is Polly v8 integrated with the .NET host — **DI-registered named pipelines** (`AddResiliencePipeline` + `ResiliencePipelineProvider`), **config-bound** settings, and **built-in telemetry** — the recommended way to apply resilience.
- It powers the HTTP **`AddStandardResilienceHandler`** (the one-liner for outbound HTTP resilience — [Ch22 §09](09-HttpResilience.md)).
- **Bind resilience parameters to configuration** (per-environment tuning, startup-validated) and rely on its **automatic metrics/traces** (retry counts, circuit state) flowing to OpenTelemetry ([Ch26](../26-Observability/README.md)).
- Build/register pipelines **once** (shared circuit state); prefer this package over hand-rolled Polly for DI/config/observability.

→ Next: [04-Retry.md](04-Retry.md)
