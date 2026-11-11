# Health Checks

## What it is

A **health check** is an endpoint that reports whether an app instance, and the dependencies it needs, is functioning. Load balancers, Kubernetes, App Service and uptime monitors poll it to decide whether to **route traffic to** the instance, **stop routing** to it, or **restart** it. ASP.NET Core has health checks built in (`Microsoft.Extensions.Diagnostics.HealthChecks`).

```csharp
builder.Services.AddHealthChecks()
    .AddCheck("self", () => HealthCheckResult.Healthy(), tags: ["live"])  // the process is responsive
    .AddDbContextCheck<AppDbContext>("db", tags: ["ready"])               // can reach the database
    .AddCheck<RedisHealthCheck>("redis", tags: ["ready"]);                 // custom check

var app = builder.Build();
app.MapHealthChecks("/health/live",  new() { Predicate = c => c.Tags.Contains("live") });
app.MapHealthChecks("/health/ready", new() { Predicate = c => c.Tags.Contains("ready") });
app.Run();
```

`GET /health/ready` returns **200 Healthy** or **503 Unhealthy** with a plain-text body (`Healthy`/`Degraded`/`Unhealthy`) by default.

## Why it exists

An orchestrator can only keep a system available if it can tell which instances are working. A process can be **running** without being **useful**: it can be deadlocked, still warming up, or unable to reach its database. Health checks are the contract between your app and the platform. They're how rolling updates, autoscaling, zero-downtime deploys and self-healing work.

---

## Liveness vs readiness: the crucial distinction

Kubernetes (and similar platforms) use **separate probes**. Conflating them causes restart storms or dropped traffic:

| Probe | Question | If it fails | Should check |
|---|---|---|---|
| **Liveness** | "Is the process alive (not deadlocked or wedged)?" | **restart** the container | **only the app itself**, *not* dependencies |
| **Readiness** | "Can it serve traffic right now?" | **stop routing** traffic to it (no restart) | the app **plus** critical dependencies (DB, cache, queue) |
| **Startup** | "Has it finished starting?" | keep waiting; other probes are disabled until it passes | usually the liveness endpoint |

**Why it matters.** If **liveness** checks the database and the database blips, Kubernetes **restarts every pod**. That amplifies a 10-second database hiccup into an app-wide outage, with cold starts on top. Liveness must check *only the app*. **Readiness** checks dependencies: a database outage takes instances out of rotation, but doesn't kill them, and they rejoin automatically when it recovers.

```yaml
# Kubernetes probes
livenessProbe:  { httpGet: { path: /health/live,  port: 8080 }, periodSeconds: 10 }
readinessProbe: { httpGet: { path: /health/ready, port: 8080 }, periodSeconds: 5 }
startupProbe:   { httpGet: { path: /health/live,  port: 8080 }, periodSeconds: 5, failureThreshold: 30 }  # up to 150 s to start
```

A **startup probe** gives a slow-starting app (migrations, cache warm-up, a large JIT workload) time to come up before liveness can kill it. Without one, slow starters crash-loop. See [34-Deployment/04-Kubernetes.md](../34-Deployment/04-Kubernetes.md).

---

## Health statuses

| Status | Meaning | Default HTTP code |
|---|---|---|
| `Healthy` | fully operational | 200 |
| `Degraded` | working but impaired (for example the cache is down, so it's slower, but it can still serve) | **200** |
| `Unhealthy` | not functioning | 503 |

`Degraded` is useful. A failing **non-critical** dependency shouldn't take the instance out of rotation, but the problem should still be visible to monitoring. You can change the mapping with `HealthCheckOptions.ResultStatusCodes`.

```csharp
public sealed class RedisHealthCheck(IConnectionMultiplexer redis) : IHealthCheck
{
    public async Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken ct = default)
    {
        try
        {
            var latency = await redis.GetDatabase().PingAsync();
            return latency < TimeSpan.FromMilliseconds(200)
                ? HealthCheckResult.Healthy($"Redis reachable ({latency.TotalMilliseconds:F0} ms)")
                : HealthCheckResult.Degraded($"Redis slow ({latency.TotalMilliseconds:F0} ms)");
        }
        catch (Exception ex)
        {
            return new HealthCheckResult(context.Registration.FailureStatus, "Redis unreachable", ex);
        }
    }
}

builder.Services.AddHealthChecks()
    .AddCheck<RedisHealthCheck>("redis", failureStatus: HealthStatus.Degraded,   // cache down = degraded, not dead
                                tags: ["ready"], timeout: TimeSpan.FromSeconds(2));
```

Return `context.Registration.FailureStatus` instead of hard-coding `Unhealthy`, so whoever registers the check decides how severe a failure is. The per-check `timeout` stops a hung dependency from hanging the probe.

---

## Ready-made checks

```csharp
builder.Services.AddHealthChecks()
    .AddDbContextCheck<AppDbContext>()                                   // Microsoft.Extensions.Diagnostics.HealthChecks.EntityFrameworkCore
    .AddSqlServer(sqlConnectionString)                                   // AspNetCore.HealthChecks.SqlServer
    .AddNpgSql(pgConnectionString)                                       // AspNetCore.HealthChecks.NpgSql
    .AddRedis(redisConnectionString)                                     // AspNetCore.HealthChecks.Redis
    .AddRabbitMQ()                                                       // AspNetCore.HealthChecks.Rabbitmq
    .AddUrlGroup(new Uri("https://upstream/health/ready"), "upstream");  // a downstream HTTP dependency
```

The community **`AspNetCore.HealthChecks.*`** packages provide checks for databases, caches, brokers, cloud services and HTTP endpoints. Aspire integrations register checks for their resources automatically ([33-Aspire/03-ServiceDefaults.md](../33-Aspire/03-ServiceDefaults.md)).

Be careful with **`AddUrlGroup` on readiness**. If service A's readiness depends on service B's, an outage in B takes A out of rotation as well, and that can cascade. Only include dependencies without which the instance truly can't serve anything.

---

## Detailed responses

By default the body is only the overall status. A custom `ResponseWriter` emits per-check detail for dashboards:

```csharp
app.MapHealthChecks("/health/details", new HealthCheckOptions
{
    ResponseWriter = async (ctx, report) =>
    {
        ctx.Response.ContentType = "application/json";
        await ctx.Response.WriteAsJsonAsync(new
        {
            status = report.Status.ToString(),
            totalMs = report.TotalDuration.TotalMilliseconds,
            checks = report.Entries.Select(e => new
            {
                name = e.Key,
                status = e.Value.Status.ToString(),
                e.Value.Description,
                ms = e.Value.Duration.TotalMilliseconds,
            }),
        });
    },
}).RequireAuthorization("Ops");          // detail is internal-only
```

The `AspNetCore.HealthChecks.UI` package adds a dashboard that polls many services.

---

## Securing health endpoints

Detailed health output reveals your infrastructure: which databases, caches and services exist, and which are failing.
- **Probe endpoints** (`/health/live`, `/health/ready`) can return a bare status. Restrict them to the internal network or a management port where you can: `.RequireHost("*:8081")`.
- **Detailed endpoints** belong behind authorization (`.RequireAuthorization(...)`) or are internal only.
- Exclude probe traffic from request metrics and logs (`.DisableHttpMetrics()` in .NET 8+) so polling every few seconds doesn't drown out real traffic.

The Aspire service defaults map `/health` and `/alive` **only in the Development environment** for exactly this reason. In production you decide how to expose them.

---

## Health checks + graceful shutdown (zero-downtime deploys)

When an instance is told to stop (a deploy or scale-down sends SIGTERM), in-flight requests should finish and **no new** requests should arrive:

```
SIGTERM →
  instance stops being "ready" (the orchestrator removes it from the endpoints)
  → the load balancer stops sending NEW requests (this propagation takes a few seconds!)
  → in-flight requests drain within the host's shutdown timeout
  → the process exits cleanly → no dropped requests
```

In Kubernetes, the pod is removed from service endpoints when termination starts. Because that removal propagates **asynchronously**, the app should keep serving for a few seconds after SIGTERM. Use a `preStop` sleep in the pod spec, or delay shutdown in the app with `HostOptions.ShutdownTimeout` plus a readiness check that turns `Unhealthy` once `IHostApplicationLifetime.ApplicationStopping` fires. The host's graceful shutdown is covered in [17-HostingDIConfig/01-GenericHost.md](../17-HostingDIConfig/01-GenericHost.md) and [25-BackgroundProcessing/08-ReliabilityAndScale.md](../25-BackgroundProcessing/08-ReliabilityAndScale.md).

---

## Health checks as an observability signal

Health checks are a **coarse, per-instance, binary** signal. They're different from the fine-grained observability pillars:

```
Health checks → "is this instance up / ready?"       (binary, per instance, for the orchestrator)
Metrics       → "how is the fleet performing?"        (aggregate trends, dashboards, alerts)
Traces        → "where did this request slow/fail?"   (per request, across services)
Logs          → "what exactly happened?"              (detailed events)
```

- They drive **infrastructure decisions** (route or restart) and feed **uptime monitoring**.
- A passing check means "up and ready", **not** "performing well". Use metrics, traces and logs to understand behavior.
- Results can be pushed periodically to monitoring through an **`IHealthCheckPublisher`** (for example to Application Insights or Prometheus), which gives fleet-readiness dashboards over time.

---

## Common bugs

### Liveness checking dependencies, causing restart storms

The cardinal mistake. A database or cache blip fails liveness, so the orchestrator restarts every instance and the outage gets worse. **Liveness checks only the app**, and readiness checks dependencies.

### Slow or heavy checks

Checks are polled every few seconds. An expensive one (a full query, a large computation, no timeout) slows the probes, adds load, and can make a healthy app look dead. Keep them light (a ping or `SELECT 1`) and set timeouts.

### Exposing detailed health publicly

Per-check detail leaks your dependency map. Return a bare status publicly, and keep detail internal or behind auth.

### No readiness drain on shutdown

Without a drain window, the load balancer keeps sending requests to a terminating instance and they're dropped. Add a `preStop` delay or an app-side shutdown delay.

### Treating `Degraded` as failure

Returning `Unhealthy` for a non-critical dependency takes you out of rotation unnecessarily. Use `failureStatus: HealthStatus.Degraded` for impaired-but-serving states.

### No startup probe for slow starts

Liveness kills an app that's still warming up, which leads to crash loops. Add a startup probe (or an initial delay).

### Cascading readiness through downstream services

Readiness that checks every downstream HTTP service turns one service's outage into a fleet-wide one. Include only true hard dependencies.

### Treating health checks as full observability

"All green" doesn't mean users are happy. Pair health checks with SLO-based alerting on metrics.

---

## Performance notes

- Checks registered for an endpoint run **in parallel** for each request to it. The probe takes as long as the slowest check, so per-check timeouts matter.
- Cache expensive results yourself, for example re-checking a slow dependency every 30 s and returning the cached result in between. Probes may hit every instance every few seconds.

## When to use / when to avoid

- **Use** separate liveness, readiness and (for slow starters) startup endpoints for every service deployed behind an orchestrator or load balancer.
- **Avoid** putting business logic or deep dependency fan-out into health checks. They should answer "can this instance do its job right now?" quickly.

---

## Summary

- Health checks report instance health to orchestrators and load balancers: `AddHealthChecks()` + `MapHealthChecks()`, with tags to expose separate endpoints.
- **Liveness = only the app** (failure means restart). **Readiness = app + hard dependencies** (failure means stop routing). **Startup** protects slow starters. Mixing them up causes restart storms.
- Statuses: **Healthy (200)**, **Degraded (200, visible)**, **Unhealthy (503)**. Use `failureStatus` and per-check timeouts.
- Keep checks **fast**. Use `AspNetCore.HealthChecks.*` or custom `IHealthCheck`s. Don't cascade readiness through downstream services.
- **Secure** detailed endpoints, and exclude probes from request metrics.
- Wire readiness and a drain delay into **graceful shutdown** for zero-downtime deploys.
- Health checks are a coarse signal. Use metrics, traces and logs to understand behavior.

→ Next: [Questions.md](Questions.md)
