# Spring 01 — Dependency Injection & IoC

> Maps to ASP.NET Core's `Microsoft.Extensions.DependencyInjection`. Spring's IoC container manages **beans**; registration is by **component scanning** + annotations, not explicit `services.Add*` calls.

---

## ⚡ TL;DR

1. **Beans, not service registrations.** You annotate a class `@Component`/`@Service`/`@Repository`/`@Configuration`, and Spring discovers it via **component scanning** — no central `Program.cs` registration list.
2. **Constructor injection is the norm** (and recommended). A single constructor is auto-wired — you don't even need `@Autowired`.
3. **Scopes map cleanly:** `singleton` (default) ≈ Singleton, `prototype` ≈ Transient, `request`/`session` ≈ Scoped.
4. **`@Configuration` + `@Bean`** is how you register third-party types you can't annotate — the analog of `services.AddSingleton(...)` with a factory.
5. **Profiles & conditions** (`@Profile`, `@ConditionalOnProperty`) replace environment-based registration branching.

---

## ASP.NET Core → Spring mapping

| ASP.NET Core | Spring |
|---|---|
| `services.AddSingleton<T>()` | `@Component`/`@Service` (default scope) or `@Bean` |
| `services.AddScoped<T>()` | `@Scope("request")` (web) |
| `services.AddTransient<T>()` | `@Scope("prototype")` |
| ctor injection | ctor injection (same) |
| `IServiceProvider` | `ApplicationContext` |
| `services.AddSingleton(factory)` | `@Bean` method in a `@Configuration` class |
| `[FromKeyedServices]` | `@Qualifier` / `@Primary` |
| `IEnumerable<T>` (all impls) | `List<T>` / `Map<String,T>` injected |
| `IOptions<T>` | `@ConfigurationProperties` bean |
| environment-based registration | `@Profile` / `@Conditional*` |
| `IHostedService` | `@Component` implementing lifecycle / `@Scheduled` |

---

## ✅ Same as C#

- Inversion of control: the container constructs your graph and injects dependencies.
- Constructor injection is preferred; lifetimes/scopes exist with the same semantics.
- You can inject "all implementations of an interface" as a collection.
- Captive-dependency hazard exists (injecting a shorter-lived bean into a singleton).

---

## 🔀 Key differences

### 1. Declaration by annotation + scanning, not central registration

```csharp
// C# — explicit registration in Program.cs
builder.Services.AddScoped<IOrderService, OrderService>();
builder.Services.AddSingleton<IPriceCalculator, PriceCalculator>();
```

```java
// Java — the class declares itself; @ComponentScan (via @SpringBootApplication) finds it
@Service
public class OrderService {                       // implicitly a singleton bean
    private final PriceCalculator calculator;
    private final OrderRepository repository;

    public OrderService(PriceCalculator calculator, OrderRepository repository) {
        this.calculator = calculator;             // constructor injection, no @Autowired needed
        this.repository = repository;
    }
}

@Component
public class PriceCalculator { }
```

The stereotype annotations are interchangeable for DI but signal intent:
`@Component` (generic), `@Service` (business logic), `@Repository` (data access, adds
exception translation), `@Controller`/`@RestController` (web). Spring scans the package of
your `@SpringBootApplication` class and below.

### 2. Registering types you don't own: `@Configuration` + `@Bean`

```java
@Configuration
public class AppConfig {

    @Bean
    public ObjectMapper objectMapper() {          // like services.AddSingleton(sp => new ...)
        return new ObjectMapper().findAndRegisterModules();
    }

    @Bean
    public RestClient restClient(RestClient.Builder builder) {   // deps injected as params
        return builder.baseUrl("https://api.example.com").build();
    }
}
```

This is the equivalent of a factory registration — use it for third-party classes (HTTP
clients, mappers, data sources) that can't carry `@Component`.

### 3. Scopes

```java
@Service
@Scope("singleton")     // DEFAULT — one instance for the whole container
public class CacheService { }

@Component
@Scope("prototype")     // new instance every injection/lookup (≈ Transient)
public class ReportBuilder { }

@Component
@Scope(value = "request", proxyMode = ScopedProxyMode.TARGET_CLASS)   // per HTTP request (≈ Scoped)
public class RequestContext { }
```

Note the **defaults differ**: Spring beans are **singleton by default**; ASP.NET Core makes
you choose. Injecting a `request`/`prototype` bean into a singleton needs a scoped proxy (the
`proxyMode` above), otherwise you capture one instance forever — the captive-dependency trap.

### 4. Disambiguation: `@Qualifier` and `@Primary`

```java
public interface PaymentGateway { }

@Component @Primary
class StripeGateway implements PaymentGateway { }   // chosen by default

@Component @Qualifier("paypal")
class PayPalGateway implements PaymentGateway { }

@Service
class CheckoutService {
    CheckoutService(@Qualifier("paypal") PaymentGateway gateway) { ... }  // pick a specific one
}
```

Inject all implementations as a collection (like `IEnumerable<T>`):

```java
@Service
class Dispatcher {
    Dispatcher(List<PaymentGateway> all, Map<String, PaymentGateway> byName) { ... }
}
```

### 5. Lifecycle hooks

```java
@Service
public class ConnectionPool {
    @PostConstruct void init()    { /* after injection — like ctor finalization / OnStart */ }
    @PreDestroy   void shutdown() { /* on container shutdown — like IDisposable/IHostedService stop */ }
}
```

`@PostConstruct`/`@PreDestroy` ≈ init/dispose. For app-lifecycle work, implement
`ApplicationRunner`/`CommandLineRunner` (runs at startup) instead of an `IHostedService` for
one-shot tasks.

### 6. Profiles & conditional beans (environment-based wiring)

```java
@Configuration
@Profile("dev")
class DevConfig { @Bean DataSource ds() { return h2InMemory(); } }

@Configuration
@Profile("prod")
class ProdConfig { @Bean DataSource ds() { return postgres(); } }

@Bean
@ConditionalOnProperty(name = "feature.cache", havingValue = "true")
CacheManager cacheManager() { ... }
```

`@Profile` ≈ branching on `IHostEnvironment`; `@ConditionalOnProperty`/`@ConditionalOnMissingBean`
power Spring Boot's auto-configuration (provide a bean only if you haven't defined your own).

---

## 🪤 Traps for C# developers

- **Beans are singleton by default** — don't assume per-request; annotate `@Scope` when you need otherwise.
- **Field injection (`@Autowired` on a field) is discouraged** — it hides dependencies and breaks testability; use constructor injection.
- **Captive dependency:** injecting a `prototype`/`request` bean into a singleton without a scoped proxy gives you one stale instance.
- **Component scanning is package-based** — beans outside your `@SpringBootApplication`'s package tree aren't found unless you add `@ComponentScan(basePackages=...)`.
- **Circular dependencies** between constructor-injected beans fail at startup (Spring 2.6+ forbids them by default) — refactor or use `@Lazy`.
- **`@Bean` method calls are proxied** — calling one `@Bean` method from another in a `@Configuration` returns the managed singleton, not a new object (CGLIB magic).
- **No compile-time DI verification** — missing/ambiguous beans fail at startup, not compile time (unlike some C# DI analyzers).

---

## 🎯 Idiom shift

- Annotate components (`@Service`/`@Component`/`@Repository`) and let **scanning** wire them — stop maintaining a central registration list.
- Use **constructor injection** with `final` fields; skip `@Autowired` on single-constructor classes.
- Register third-party types via **`@Bean` methods** in `@Configuration` classes.
- Reach for **`@Profile`/`@Conditional*`** instead of environment `if`-branches.
- Remember beans default to **singleton**; use scoped proxies for shorter-lived beans.

→ Next: [02-SpringBoot-Web.md](02-SpringBoot-Web.md)
