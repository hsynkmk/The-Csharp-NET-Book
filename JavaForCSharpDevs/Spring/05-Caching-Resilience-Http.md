# Spring 05 — Caching, Resilience & HTTP Clients

> Maps to [Caching-Resilience-Http](../../37-Study/18-Caching-Resilience-Http.md). `@Cacheable` replaces `IMemoryCache`/`IDistributedCache`, **Resilience4j** replaces Polly, and **`RestClient`/`WebClient`** replace `IHttpClientFactory`.

---

## ⚡ TL;DR

1. **Declarative caching:** annotate a method `@Cacheable` and Spring caches its return by arguments — like a smarter, attribute-driven `IMemoryCache.GetOrCreate`. Backends (Caffeine, Redis) are pluggable.
2. **Resilience4j is the Polly of Java:** `@Retry`, `@CircuitBreaker`, `@RateLimiter`, `@Bulkhead`, `@TimeLimiter` — annotation-driven, with a programmatic API too.
3. **HTTP clients:** **`RestClient`** (synchronous, fluent — the modern `RestTemplate` replacement) and **`WebClient`** (reactive). Plus **declarative HTTP interfaces** (`@HttpExchange`) ≈ Refit.
4. **All three are proxy-based annotations** — same self-invocation caveat as `@Transactional` (see [03-SpringData-JPA](03-SpringData-JPA.md)).

---

## ASP.NET Core → Spring mapping

| ASP.NET Core | Spring |
|---|---|
| `IMemoryCache` | `@Cacheable` + `CaffeineCacheManager` |
| `IDistributedCache` (Redis) | `@Cacheable` + `RedisCacheManager` |
| `cache.GetOrCreate(key, ...)` | `@Cacheable(cacheNames, key)` |
| cache eviction | `@CacheEvict` / `@CachePut` |
| Polly retry | Resilience4j `@Retry` |
| Polly circuit breaker | `@CircuitBreaker` |
| Polly timeout | `@TimeLimiter` |
| Polly bulkhead | `@Bulkhead` |
| Polly rate limit | `@RateLimiter` |
| `IHttpClientFactory` + typed clients | `RestClient` / declarative `@HttpExchange` |
| `HttpClient` | `RestClient` (sync) / `WebClient` (reactive) |
| Refit | `@HttpExchange` HTTP interface |

---

## ✅ Same as C#

- Cache-aside with key-based lookup, TTL, and eviction.
- In-memory vs distributed cache backends.
- Retry with backoff, circuit breakers, timeouts, bulkheads, rate limiting.
- Centralized HTTP client config (base URL, default headers, interceptors).

---

## 🔀 Key differences

### 1. Declarative caching

```java
@EnableCaching                      // turn it on (once, on a @Configuration class)
@Configuration
class CacheConfig {
    @Bean CacheManager cacheManager() {
        return new CaffeineCacheManager("products");   // in-memory; swap for Redis impl
    }
}

@Service
public class ProductService {

    @Cacheable(cacheNames = "products", key = "#id")
    public Product find(Long id) { return slowLookup(id); }   // result cached by id

    @CachePut(cacheNames = "products", key = "#product.id")
    public Product update(Product product) { return repo.save(product); }   // refresh cache

    @CacheEvict(cacheNames = "products", key = "#id")
    public void delete(Long id) { repo.deleteById(id); }      // remove from cache
}
```

```csharp
// ASP.NET Core equivalent (manual)
var product = await cache.GetOrCreateAsync($"product:{id}", e => SlowLookup(id));
```

The win over `IMemoryCache`: it's **declarative** — no manual key building or get-or-create
plumbing. `key` is a SpEL expression over the method args. Redis backing just swaps the
`CacheManager` (add `spring-boot-starter-data-redis`).

### 2. Resilience4j (the Polly analog)

```java
// build.gradle: io.github.resilience4j:resilience4j-spring-boot3
@Service
public class InventoryClient {

    @Retry(name = "inventory", fallbackMethod = "fallback")
    @CircuitBreaker(name = "inventory", fallbackMethod = "fallback")
    @TimeLimiter(name = "inventory")
    public CompletableFuture<Stock> getStock(String sku) {
        return CompletableFuture.supplyAsync(() -> remote.fetch(sku));
    }

    private CompletableFuture<Stock> fallback(String sku, Throwable t) {
        return CompletableFuture.completedFuture(Stock.unknown(sku));   // graceful degradation
    }
}
```

Configured in `application.yml` (≈ Polly policy registry):

```yaml
resilience4j:
  retry:
    instances:
      inventory: { max-attempts: 3, wait-duration: 200ms }
  circuitbreaker:
    instances:
      inventory: { sliding-window-size: 10, failure-rate-threshold: 50 }
```

Order matters (the annotations compose as: `Retry( CircuitBreaker( RateLimiter( TimeLimiter( Bulkhead( call ) ) ) ) )` by default). There's also a fully programmatic API (`RetryRegistry`,
`CircuitBreaker.decorateSupplier(...)`) if you don't want annotations.

### 3. HTTP clients: `RestClient` (sync)

```java
@Bean
RestClient inventoryRestClient(RestClient.Builder builder) {     // builder is auto-configured
    return builder.baseUrl("https://inventory.example.com")
                  .defaultHeader("Accept", "application/json")
                  .build();
}

// use it
Stock stock = restClient.get()
        .uri("/stock/{sku}", sku)
        .retrieve()
        .body(Stock.class);                 // deserialized via Jackson

restClient.post().uri("/orders").body(order).retrieve().toBodilessEntity();
```

`RestClient` (Spring 6.1+) is the modern, fluent, synchronous client — pair it with virtual
threads for scalability (see [../09-Concurrency.md](../09-Concurrency.md)). `RestTemplate`
still exists but is in maintenance mode. `WebClient` is the reactive option (`Mono`/`Flux`).

### 4. Declarative HTTP interfaces (the Refit analog)

```java
@HttpExchange(url = "/stock", accept = "application/json")
public interface InventoryApi {
    @GetExchange("/{sku}")
    Stock getStock(@PathVariable String sku);

    @PostExchange
    void reserve(@RequestBody Reservation reservation);
}

// wire it once
@Bean
InventoryApi inventoryApi(RestClient.Builder builder) {
    RestClient client = builder.baseUrl("https://inventory.example.com").build();
    var factory = HttpServiceProxyFactory.builderFor(RestClientAdapter.create(client)).build();
    return factory.createClient(InventoryApi.class);
}
```

Define an interface, get a generated client — exactly the Refit pattern, built into Spring.

---

## 🪤 Traps for C# developers

- **Annotations need enabling** — `@Cacheable` does nothing without `@EnableCaching`; method security/transactions are similar. Resilience4j needs its starter on the classpath.
- **Proxy self-invocation** — calling a `@Cacheable`/`@Retry` method from within the same class bypasses the proxy (no caching/retry). Call through the injected bean.
- **Cache key correctness** — the default key is all args; for one-arg methods that's fine, but custom `key` SpEL is needed otherwise. Caching mutable returns can leak shared state.
- **Caching `void`/`Optional`/`null`** — `@Cacheable` on `null` returns may or may not cache depending on `unless`/`cache-null-values`; be explicit.
- **`@TimeLimiter` requires an async return** (`CompletableFuture`) — it can't interrupt a plain blocking call.
- **Resilience4j annotation order** is fixed/defined — know the wrapping order so retry-around-circuit-breaker behaves as intended.
- **`RestTemplate` is legacy** — new code should use `RestClient` or `WebClient`; don't copy old tutorials.
- **Reactive `WebClient` blocking** — calling `.block()` defeats the purpose and can deadlock the event loop; only block at the edge or use `RestClient` for sync needs.

---

## 🎯 Idiom shift

- Cache with **`@Cacheable`/`@CachePut`/`@CacheEvict`** + `@EnableCaching`; swap backends via the `CacheManager` bean.
- Use **Resilience4j annotations** (`@Retry`, `@CircuitBreaker`, `@TimeLimiter`) configured in `application.yml` instead of Polly policies.
- Default to **`RestClient`** (sync + virtual threads); use **`WebClient`** only for reactive stacks.
- Prefer **declarative `@HttpExchange` interfaces** for typed clients (the Refit experience).

→ Next: [06-Observability-Messaging-Background.md](06-Observability-Messaging-Background.md)
