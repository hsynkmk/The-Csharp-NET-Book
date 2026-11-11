# Ecosystem Map — The Library Families

## Orienting yourself

Beyond the runtime and BCL, .NET has families of libraries for building real applications. This map names the major ones and what each is for, so the rest of the book has context. Most are open source under the .NET Foundation and ship as NuGet packages (some in the SDK, some you add).

```
                         ┌─────────────────────────────┐
                         │   Your application            │
                         └──────────────┬──────────────┘
        ┌───────────────────────────────┼────────────────────────────────┐
   Web / API            Data            Client UI          Cross-cutting
   ─────────            ────            ─────────          ─────────────
   ASP.NET Core         EF Core         Blazor             DI / Config / Logging
   Minimal APIs         Dapper          MAUI               Polly (resilience)
   gRPC / SignalR       ADO.NET         WPF / WinUI         OpenTelemetry
                        Redis cache     WinForms            Aspire (orchestration)
        └───────────────────────────────┼────────────────────────────────┘
                         ┌──────────────┴──────────────┐
                         │   BCL + Runtime (Ch01–02)     │
                         └─────────────────────────────┘
```

---

## Web & services

### ASP.NET Core — [Chapter 18](../18-AspNetCore/README.md)
The flagship framework for HTTP applications: web APIs, server-rendered UI (MVC, Razor Pages), and the host for Blazor. **Minimal APIs** are the modern, low-ceremony way to build endpoints; **MVC** suits larger apps. Includes middleware, routing, model binding, validation, OpenAPI, auth, rate limiting, and health checks.

### gRPC — [Chapter 21](../21-NetworkingHttp/README.md)
High-performance, contract-first RPC over HTTP/2 using Protocol Buffers. Ideal for service-to-service communication where speed and strong contracts matter.

### SignalR — [Chapter 21](../21-NetworkingHttp/README.md)
Real-time, bidirectional communication (WebSockets with fallbacks). For live dashboards, chat, notifications, collaborative apps.

### HttpClient / IHttpClientFactory — [Chapter 21](../21-NetworkingHttp/README.md)
The client side of HTTP. `IHttpClientFactory` manages handler lifetimes correctly (avoiding socket exhaustion) and composes with resilience.

---

## Data & caching

### Entity Framework Core — [Chapter 19](../19-EFCore/README.md)
The flagship ORM: map C# classes to database tables, query with LINQ, track changes, run migrations. Productive and feature-rich; supports SQL Server, PostgreSQL, SQLite, and more.

### Dapper / ADO.NET — [Chapter 20](../20-DataAndCaching/README.md)
Lightweight data access. **ADO.NET** is the low-level database API (connections, commands, readers). **Dapper** is a thin, fast micro-ORM over it — when you want SQL control with minimal mapping overhead.

### Caching — [Chapter 20](../20-DataAndCaching/README.md)
`IMemoryCache` (in-process), `IDistributedCache` (Redis/SQL for multi-instance), **HybridCache** (.NET 9+, combines both), and ASP.NET Core **output caching**.

---

## Background work & messaging

### Background processing — [Chapter 25](../25-BackgroundProcessing/README.md)
`IHostedService`/`BackgroundService` for in-process background work, Worker Services for headless hosts, and durable job systems (Hangfire, Quartz.NET) for scheduling and retries.

### Messaging — [Chapter 24](../24-Messaging/README.md)
Inter-service communication via brokers: `Channel<T>` (in-process), MassTransit (abstraction), RabbitMQ, Azure Service Bus, Kafka. For decoupling, queues, and event-driven systems.

---

## Client UI

### Blazor — [Chapter 27](../27-Blazor/README.md)
Build interactive web UI in C# (instead of JavaScript). Runs **Server-side** (over SignalR), in the browser via **WebAssembly**, or as **Hybrid** (in MAUI/desktop). Component-based.

### .NET MAUI — [Chapter 28](../28-MAUI/README.md)
**Multi-platform App UI** — one codebase for iOS, Android, macOS, and Windows native apps. The evolution of Xamarin.Forms.

### WPF / WinUI 3 / WinForms — [Chapter 29](../29-Desktop/README.md)
Windows desktop UI frameworks. **WinForms** (classic, simple), **WPF** (rich, XAML, mature), **WinUI 3** (modern Windows look). All Windows-only.

---

## Cross-cutting concerns

### Hosting, DI, Configuration — [Chapter 17](../17-HostingDIConfig/README.md) & [Chapter 17](../17-HostingDIConfig/README.md)
The **Generic Host** wires up dependency injection (`IServiceProvider`), configuration (`IConfiguration`/`IOptions`), logging (`ILogger`), and lifetime — the backbone shared by every modern .NET app, web or not.

### Resilience — [Chapter 22](../22-Resilience/README.md)
**Polly** and **Microsoft.Extensions.Resilience**: retry, circuit breaker, timeout, fallback, hedging — handling transient failures in distributed systems.

### Observability — [Chapter 26](../26-Observability/README.md)
Logging (`ILogger`, Serilog), metrics, and distributed tracing — converging on **OpenTelemetry**, the vendor-neutral industry standard.

### .NET Aspire — [Chapter 33](../33-Aspire/README.md)
Cloud-native **orchestration**: model your multi-service app (API + worker + database + cache) in C#, get service discovery, telemetry, a live dashboard, and consistent deployment. The modern way to compose distributed .NET apps.

---

## Quality & shipping

### Testing — [Chapter 31](../31-Testing/README.md)
xUnit/NUnit/MSTest, integration testing with `WebApplicationFactory`, real dependencies via Testcontainers, Blazor component tests with bUnit. (Language-level testing is in Chapter 31.)

### Deployment — [Chapter 34](../34-Deployment/README.md)
Docker, Kubernetes, Native AOT, ReadyToRun, single-file, and the publish-mode choices.

### Azure Integration — [Chapter 35](../35-Azure/README.md)
Functions (serverless), App Service, Service Bus, Blob/Queue/Table Storage, Cosmos DB — the most common cloud targets for .NET.

### Performance & Tooling — [Chapter 32](../32-Performance/README.md)
BenchmarkDotNet, profilers, and the `dotnet-counters`/`-trace`/`-dump` diagnostic tools.

---

## Notable libraries you'll meet (not all covered in depth)

| Library | Purpose |
|---|---|
| **MediatR** | In-process messaging / CQRS dispatch ([Ch36](../36-BestPractices/18-CQRS.md)). Commercially licensed since 2025 (free tiers exist); the pattern is easy to hand-roll |
| **FluentValidation** | Validation rules ([Ch18](../18-AspNetCore/README.md)) |
| **AutoMapper / Mapperly** | Object-to-object mapping. AutoMapper became commercially licensed in 2025; Mapperly is free, source-generated and AOT-safe |
| **Serilog** | Structured logging ([Ch26](../26-Observability/README.md)) |
| **xUnit / NSubstitute / Moq / AwesomeAssertions** | Testing ([Ch31](../31-Testing/README.md)). FluentAssertions v8+ is commercial for commercial use; AwesomeAssertions is the free fork |
| **ML.NET / Semantic Kernel** | Machine learning / AI orchestration |
| **Newtonsoft.Json** | JSON (legacy default; STJ is now built-in) |

---

## How to read the rest of this book

- **Foundations** (Ch12–03): runtime, BCL, hosting/DI — read these first; everything builds on them.
- **Building applications** (Ch18–10): pick the chapters matching what you're building (web, data, messaging, background work, HTTP, identity).
- **Cross-cutting** (Ch22–13): resilience, observability, configuration — apply everywhere.
- **Client UI** (Ch27–16): Blazor, MAUI, desktop.
- **Quality & ship** (Ch31–21): testing, Aspire, deployment, Azure, performance.
- **Expert** (Ch36): architecture and patterns at scale.

The README's **learning paths** suggest sequences for common goals (new-to-.NET, senior backend, mobile/desktop, performance, cloud-native).

---

## Summary

- .NET's ecosystem groups into **web/services** (ASP.NET Core, gRPC, SignalR), **data** (EF Core, Dapper, caching), **background/messaging** (hosted services, brokers), **client UI** (Blazor, MAUI, desktop), and **cross-cutting** (DI/config/logging, resilience, observability, Aspire).
- Most are open source NuGet packages under the .NET Foundation; the **Generic Host** (DI + config + logging) is the shared backbone.
- **.NET Aspire** is the modern composition/orchestration layer tying services together.
- Read foundations (Ch12–03) first, then the chapters matching your workload.

→ Next: [Questions.md](Questions.md)
