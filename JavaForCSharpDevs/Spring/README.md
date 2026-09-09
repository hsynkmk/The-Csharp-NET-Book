# Spring for ASP.NET Core Developers

> You know **ASP.NET Core + EF Core**. This section teaches **Spring Boot** as a delta — mapping middleware, DI, controllers, and EF Core onto their Spring equivalents. Targets **Spring Boot 3.5 / Java 25**. Companion to the language chapters in [../README.md](../README.md).

---

## The mental model: ASP.NET Core ↔ Spring Boot

| ASP.NET Core | Spring Boot | Notes |
|---|---|---|
| `WebApplication.CreateBuilder` + `Program.cs` | `@SpringBootApplication` + `main` | Auto-configuration replaces explicit wiring |
| `Microsoft.Extensions.DependencyInjection` | Spring IoC container | Beans instead of service registrations |
| `[ApiController]` / Minimal APIs | `@RestController` | Annotation-driven endpoints |
| Middleware pipeline | Servlet filters + Spring interceptors | Different ordering model |
| Entity Framework Core | JPA / Hibernate + Spring Data | ORM + repositories |
| `appsettings.json` + `IOptions<T>` | `application.yml` + `@ConfigurationProperties` | Config binding |
| `ILogger<T>` | SLF4J `Logger` | Logging facade |
| Polly | Resilience4j | Retry/circuit breaker |
| `IHttpClientFactory` / `HttpClient` | `RestClient` / `WebClient` | HTTP clients |
| OpenTelemetry / health checks | Micrometer + Spring Boot Actuator | Observability |
| Hosted services / `BackgroundService` | `@Scheduled` / `@Async` / listeners | Background work |
| `dotnet publish` | Spring Boot fat JAR | Deployment unit |

The single biggest difference: **Spring leans on annotations + auto-configuration**. You
declare *intent* (`@RestController`, `@Transactional`, `@Cacheable`) and Spring wires the
behavior via proxies at startup (see [../13-Reflection-Annotations.md](../13-Reflection-Annotations.md)),
where ASP.NET Core tends toward explicit registration and middleware ordering in code.

---

## 📚 Table of Contents

| # | File | Maps to (C# interview prep [18-Study](../../18-Study/README.md)) | Biggest delta |
|---|---|---|---|
| 01 | [01-DI-IoC.md](01-DI-IoC.md) | DI-Hosting-Config | Beans, scopes, component scanning, constructor injection |
| 02 | [02-SpringBoot-Web.md](02-SpringBoot-Web.md) | AspNetCore | Controllers, filters vs middleware, `@ControllerAdvice`, WebFlux |
| 03 | [03-SpringData-JPA.md](03-SpringData-JPA.md) | EFCore | JPA/Hibernate, repositories, N+1, transactions |
| 04 | [04-Security.md](04-Security.md) | Security-Auth | Filter chain, JWT, OAuth2/OIDC, method security |
| 05 | [05-Caching-Resilience-Http.md](05-Caching-Resilience-Http.md) | Caching-Resilience-Http | `@Cacheable`, Resilience4j, `RestClient` |
| 06 | [06-Observability-Messaging-Background.md](06-Observability-Messaging-Background.md) | Observability-Messaging | Actuator/Micrometer, Kafka, `@Scheduled` |
| 07 | [07-Config-Deployment.md](07-Config-Deployment.md) | Deployment-Perf | `application.yml`, profiles, fat JAR, Docker |

---

## The starter ecosystem

Spring Boot is assembled from **starters** — curated dependency bundles (like meta-packages):

| Starter | Pulls in | ASP.NET analog |
|---|---|---|
| `spring-boot-starter-web` | Spring MVC, embedded Tomcat, Jackson | ASP.NET Core MVC + Kestrel |
| `spring-boot-starter-webflux` | Reactive stack (Netty, Reactor) | minimal-API + reactive |
| `spring-boot-starter-data-jpa` | Hibernate, Spring Data, JDBC | EF Core |
| `spring-boot-starter-security` | Spring Security | ASP.NET Core auth |
| `spring-boot-starter-actuator` | metrics, health, info endpoints | health checks + telemetry |
| `spring-boot-starter-validation` | Bean Validation (Hibernate Validator) | DataAnnotations / FluentValidation |
| `spring-boot-starter-test` | JUnit 5, Mockito, AssertJ, Spring Test | the test bundle |

Add a starter to `pom.xml`/`build.gradle` (see [../16-BuildTooling.md](../16-BuildTooling.md))
and auto-configuration wires sensible defaults — you override only what you need.

---

## A minimal Spring Boot app

```java
@SpringBootApplication            // = @Configuration + @EnableAutoConfiguration + @ComponentScan
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);   // boots context + embedded server
    }
}

@RestController
@RequestMapping("/api/greetings")
class GreetingController {
    @GetMapping("/{name}")
    public Greeting hello(@PathVariable String name) {
        return new Greeting("Hello, " + name);
    }
}

record Greeting(String message) {}    // serialized to JSON by Jackson automatically
```

```csharp
// ASP.NET Core minimal-API equivalent
var app = WebApplication.CreateBuilder(args).Build();
app.MapGet("/api/greetings/{name}", (string name) => new { message = $"Hello, {name}" });
app.Run();
```

Start with [01-DI-IoC.md](01-DI-IoC.md).
