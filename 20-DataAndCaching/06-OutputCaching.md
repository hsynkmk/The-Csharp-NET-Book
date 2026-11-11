# Output Caching

## What it is

**Output caching** stores the **rendered HTTP response** of an endpoint and serves it from the cache for later matching requests. It skips routing to the handler, the database calls and serialization entirely. ASP.NET Core has had built-in output-caching middleware since **.NET 7**. For read-heavy endpoints whose data changes infrequently, it's the single biggest performance and scale win available.

```csharp
builder.Services.AddOutputCache();
var app = builder.Build();
app.UseOutputCache();                                   // after UseRouting/UseCors/auth, before endpoints

app.MapGet("/products", (IProductSvc svc) => svc.All())
   .CacheOutput();                                      // default policy: 60 s, GET/HEAD, 200 OK

app.MapGet("/products/{id:int}", (int id, IProductSvc svc) => svc.Get(id))
   .CacheOutput(p => p.Expire(TimeSpan.FromMinutes(5)).Tag("products"));

app.Run();
```

The first request runs the handler and stores the response. Requests within the cache window get the stored bytes back without running the handler at all. MVC controllers use the `[OutputCache(Duration = 300, Tags = ["products"])]` attribute instead.

## Why it exists

Many endpoints (catalogs, public content, reference data, dashboards) return the **same bytes** to many callers. Recomputing them on every request wastes CPU, database round-trips and allocations. The older **response caching** middleware only emitted HTTP `Cache-Control` headers and relied on clients and proxies to honor them, so the server couldn't control or invalidate anything. Output caching is **server-controlled**: the server decides what to cache, for how long, and keyed by what, and it can **evict** entries the moment data changes.

---

## Where output caching fits among the caches

| Layer | Caches | Where | Key |
|---|---|---|---|
| **Output caching** | full HTTP **responses** | server (in-memory or distributed) | request (path + vary-by rules) |
| **`HybridCache`** | arbitrary **objects** (L1 + L2) | in-process + distributed | your key ([05-HybridCache.md](05-HybridCache.md)) |
| **`IMemoryCache`** | arbitrary **objects** | in-process | your key ([03-IMemoryCache.md](03-IMemoryCache.md)) |
| **`IDistributedCache`** | **`byte[]`** | out of process (Redis, SQL) | your key ([04-IDistributedCache.md](04-IDistributedCache.md)) |
| **Response caching** (legacy) | responses, via HTTP headers | client / proxies | request |
| **EF second-level cache** | **query results** | configurable | the query ([07-EFCoreSecondLevel.md](07-EFCoreSecondLevel.md)) |

The key distinction is that **output caching caches the response**, while the data caches store **values your code chooses**:

```
The same response is served to many requests (varies by only a few dimensions)?
   → Output caching: skips the handler entirely; the highest-leverage cache for read endpoints.

An expensive value/computation is reused INSIDE handlers, assembled into different responses?
   → HybridCache (or IMemoryCache / IDistributedCache).
```

They **layer**. An endpoint can be output-cached *and* its handler can use `HybridCache` for the data it assembles, which helps on output-cache misses.

---

## Default behavior: what gets cached

With the default base policy, the middleware caches **only**:
- `GET` and `HEAD` requests,
- responses with status **200 OK**,
- requests **without** an `Authorization` header and responses that **don't set cookies**,

and keeps them for **60 seconds**. Those defaults protect you from the worst mistake: caching one user's personalized response and serving it to another. If you override them (for example to cache authenticated endpoints), you take on that responsibility.

---

## Policies and expiration

```csharp
builder.Services.AddOutputCache(options =>
{
    options.AddBasePolicy(b => b.Expire(TimeSpan.FromSeconds(30)));                 // applies to all cached endpoints
    options.AddPolicy("long",    b => b.Expire(TimeSpan.FromHours(1)).Tag("static"));
    options.AddPolicy("byQuery", b => b.SetVaryByQuery("page", "size").Expire(TimeSpan.FromMinutes(5)));
    options.MaximumBodySize = 1024 * 1024;                                             // don't cache huge responses
    options.SizeLimit = 100 * 1024 * 1024;                                             // total in-memory cache size
});

app.MapGet("/feed", GetFeed).CacheOutput("long");
app.MapGet("/list", GetList).CacheOutput("byQuery");
app.MapGroup("/catalog").CacheOutput("long");                                        // a whole route group
```

Define **named policies** (expiration, vary-by rules, tags) and apply them by name to endpoints or route groups. For complex rules, implement `IOutputCachePolicy` yourself.

### Stampede protection (locking)

When a popular entry expires, hundreds of concurrent requests could all miss and hit the database at once (a **cache stampede**). Output caching **locks by default**: one request recomputes the response while the others wait for it and are then served from the cache. Turn it off per policy with `.SetLocking(false)` only if the handler is cheap.

---

## Vary-by: caching the right variations

A cached response must be keyed by **everything the response depends on**, or someone gets the wrong content:

```csharp
app.MapGet("/products", GetProducts).CacheOutput(p => p
    .SetVaryByQuery("category", "page")                    // a separate entry per category + page
    .SetVaryByHeader("Accept-Language")                    // per language
    .SetVaryByRouteValue("tenantId")                       // per tenant
    .VaryByValue(ctx => new("region", GetRegion(ctx))));   // custom key contributor
```

- **`SetVaryByQuery`**: different `?page=` / `?category=` values give different entries. (By default **all** query-string values vary the key. Restrict them to the parameters that matter.)
- **`SetVaryByHeader`**: for example `Accept-Language`, so you don't serve English to a French client.
- **`SetVaryByRouteValue`**: route values, such as a tenant.
- **`VaryByValue`**: any custom key component.

This is the cardinal output-caching trade-off. **Too few** keys serves the wrong content. **Too many** gives a low hit rate. Vary by exactly what changes the response.

---

## Invalidation by tag

When the underlying data changes, **evict** the stale responses instead of waiting for the TTL:

```csharp
app.MapGet("/products", GetAll).CacheOutput(p => p.Tag("products"));
app.MapGet("/products/{id:int}", GetOne).CacheOutput(p => p.Tag("products"));

app.MapPost("/products", async (Product p, IProductSvc svc, IOutputCacheStore cache, CancellationToken ct) =>
{
    await svc.CreateAsync(p, ct);
    await cache.EvictByTagAsync("products", ct);   // every cached "products" response is dropped
    return Results.Created($"/products/{p.Id}", p);
});
```

Tag cached endpoints, then call `EvictByTagAsync` on writes. A write then invalidates the affected reads immediately. Use a **TTL as a backstop** *and* tag eviction for freshness. Tags are the same idea `HybridCache` uses for data.

---

## Distributed output cache

The default store is **in-memory and per instance**. Behind a load balancer, each server has its own cache, so:
- hit rates fragment (each instance warms up separately), and
- a tag eviction on one instance **doesn't** evict on the others.

Back the cache with Redis to share entries and invalidation across all instances:

```csharp
builder.Services.AddStackExchangeRedisOutputCache(o =>
{
    o.Configuration = builder.Configuration.GetConnectionString("Redis");
    o.InstanceName = "myapp:";
});
```

A single instance, or a deployment that tolerates per-instance staleness, can stay in memory. That's simpler and faster.

---

## What (not) to cache

**Cache:**
- `GET` responses for data that's read far more than it's written: catalogs, configuration, public content, reference data.
- Responses that are expensive to compute or fetch.
- Responses that are identical across many users, or correctly varied by the dimensions that differ.

**Don't cache** (the defaults already skip most of these):
- non-`GET`/`HEAD` methods (writes),
- **authenticated/personalized responses**, unless you vary by user, and even then think twice,
- responses that set cookies or depend on per-request auth state,
- rapidly changing data where staleness is unacceptable. Use a very short TTL, or don't cache.

---

## Common bugs

### Wrong or missing vary-by

All requests to the endpoint share one entry, so `?page=2` returns page 1's cached content, or French users get English. Vary by everything the response depends on.

### Caching authenticated responses without per-user keys

Overriding the default policy to cache authorized endpoints without varying by user **leaks one user's data to another**. This is the most serious output-caching bug.

### No invalidation

Relying only on TTL means users see stale data after writes. Tag the endpoints and `EvictByTagAsync` on writes.

### Per-instance cache assumed to be shared

Evicting on instance A leaves stale entries on instances B and C. Use the Redis-backed store for multi-instance consistency.

### Middleware in the wrong place

`UseOutputCache()` must run **after** `UseCors`/authentication (so the cache sees the correct context) and before the endpoints. With minimal APIs, call it after `UseRouting` if you call `UseRouting` explicitly.

### Confusing output caching with legacy response caching or `IMemoryCache`

`UseResponseCaching` only sets HTTP headers and has no server-side eviction. `IMemoryCache` caches data, not responses. Pick the layer deliberately.

### Caching writes or rapidly changing data

Caching volatile data serves stale results. Cache stable reads, and tag-evict on writes.

---

## Performance notes

- A hit returns stored bytes. There's no model binding, no handler, no serialization and no database, so throughput for hot read endpoints can rise by an order of magnitude.
- Locking prevents stampedes on expiry. Keep it on for expensive handlers.
- Cap `MaximumBodySize` and `SizeLimit` so huge responses don't evict everything else.
- The Redis store adds a network hop per hit. It's still far cheaper than recomputing, but measure if you serve tiny responses at very high request rates.

## When to use / when to avoid

- **Use** it for public or tenant-wide read endpoints with stable-ish data, especially when they're expensive to compute.
- **Avoid** it for personalized responses, writes, and real-time data. Use data caching (`HybridCache`) inside handlers when responses differ but share expensive pieces.

---

## Summary

- **Output caching** (.NET 7+) caches whole **responses** on the server and skips the handler, database and serialization. It's the biggest win for read-heavy endpoints.
- It's **server-controlled**, with policies, **vary-by** rules and **tag-based invalidation** (`EvictByTagAsync`). Prefer it to legacy response caching.
- The defaults cache only `GET`/`HEAD` 200 responses without auth or cookies, for 60 s, with stampede **locking**.
- **Vary by everything** the response depends on. Never cache personalized responses without per-user keys.
- Use the **Redis-backed** store for multi-instance consistency.
- Output caching (responses) and **`HybridCache`** (data) are complementary layers.

→ Next: [07-EFCoreSecondLevel.md](07-EFCoreSecondLevel.md)
