# Glossary

Every important term used in the book, from the C# language and from the .NET platform, defined precisely. Where a term has a dedicated chapter, the chapter is linked.

---

## A

**ActivitySource / Activity** — The `System.Diagnostics` API for distributed tracing: an `ActivitySource` starts `Activity` objects (spans) that carry a TraceId/SpanId and flow across `await` via `ExecutionContext`. OpenTelemetry exports them. See [26-Observability/06-Activities.md](26-Observability/06-Activities.md).

**Aggregate (DDD)** — A cluster of domain objects treated as one consistency boundary, changed only through its root entity; one transaction should modify one aggregate. See [36-BestPractices/16-DomainPersistence.md](36-BestPractices/16-DomainPersistence.md).

**Antiforgery token** — A per-user token embedded in forms and validated on POST to defend cookie-authenticated apps against CSRF. See [23-Security/09-Antiforgery.md](23-Security/09-Antiforgery.md).

**AOT (Ahead-of-Time compilation)** — Compiling C# directly to native machine code at publish time, eliminating the JIT. .NET 7+ supports **Native AOT**. Trade-off: faster startup, smaller deployment, but no runtime code generation (no reflection emit, no dynamic loading). See [Chapter 16 §04 — Native AOT](16-InteropAOT/04-NativeAOT.md).

**AppHost (Aspire)** — The Aspire (formerly .NET Aspire) orchestration project that declares an app's services, containers and dependencies as a resource graph in C#, runs them locally and publishes a deployment manifest. See [33-Aspire/02-AppHost.md](33-Aspire/02-AppHost.md).

**Application Insights** — Azure's APM service; receives logs, metrics and traces (typically via the Azure Monitor OpenTelemetry distro). See [35-Azure/10-AppInsights.md](35-Azure/10-AppInsights.md).

**ASP.NET Core** — The cross-platform web framework of .NET: Kestrel server, middleware pipeline, routing, Minimal APIs, MVC, Razor Pages, Blazor, SignalR, gRPC. See [18-AspNetCore/README.md](18-AspNetCore/README.md).

**Assembly** — The compiled output of a .NET project: a `.dll` or `.exe` containing IL code, metadata, and resources. The unit of versioning, deployment, and security.

**AssemblyLoadContext (ALC)** — The runtime unit of assembly isolation and loading; custom ALCs enable plugins and (collectible ALCs) unloading. See [12-Runtime/04-Assemblies.md](12-Runtime/04-Assemblies.md).

**async / await** — C# keywords that let an asynchronous method pause without blocking a thread and resume when its awaited operation completes. The compiler rewrites `async` methods into a state machine. See [Chapter 08 §02 — async/await](08-Concurrency/02-AsyncAwaitFundamentals.md).

**Attribute** — Metadata attached to a type, member, or assembly. Retrieved at runtime via reflection or at compile time by analyzers/source generators.

**Authentication vs authorization** — Authentication (authn) establishes *who* the caller is; authorization (authz) decides *what* they may do. In ASP.NET Core: `UseAuthentication()` before `UseAuthorization()`. See [23-Security/01-AuthN-vs-AuthZ.md](23-Security/01-AuthN-vs-AuthZ.md).

---

## B

**BackgroundService** — Base class for long-running hosted work: override `ExecuteAsync(stoppingToken)`; started and stopped by the Generic Host. See [25-BackgroundProcessing/02-BackgroundService.md](25-BackgroundProcessing/02-BackgroundService.md).

**BCL (Base Class Library)** — The core library shipped with .NET: `System.*`, `System.Collections.*`, `System.IO.*`, etc. Available on every .NET runtime.

**Blazor** — Component-based web UI in C#. Render modes: static SSR, Interactive Server (SignalR circuit), Interactive WebAssembly, and Auto. See [27-Blazor/README.md](27-Blazor/README.md).

**Boxing** — Wrapping a value type instance in a heap-allocated object when assigned to an `object` or interface variable. Costs a heap allocation. See [Chapter 03 §07 — Boxing](03-TypeSystem/07-BoxingUnboxing.md).

**bUnit** — Testing library that renders Blazor components in memory for fast unit tests. See [31-Testing/09-bUnit.md](31-Testing/09-bUnit.md).

---

## C

**Captive dependency** — A longer-lived service holding a shorter-lived one (e.g. a singleton capturing a scoped `DbContext`), breaking the shorter lifetime's guarantees. Scope validation catches it in Development. See [17-HostingDIConfig/03-Lifetimes.md](17-HostingDIConfig/03-Lifetimes.md).

**Change tracking (EF Core)** — The `DbContext` records loaded entities and their original values so `SaveChanges` can emit the minimal INSERT/UPDATE/DELETE statements. Disable with `AsNoTracking` for read-only queries. See [19-EFCore/03-ChangeTracking.md](19-EFCore/03-ChangeTracking.md).

**Chiseled image** — Ubuntu-based, distroless-style .NET container images with no shell or package manager, running as non-root — small and low-attack-surface. See [34-Deployment/03-ChiseledImages.md](34-Deployment/03-ChiseledImages.md).

**Circuit breaker** — Resilience strategy that stops calling a failing dependency for a period after too many failures (open), then probes (half-open) before closing again. See [22-Resilience/05-CircuitBreaker.md](22-Resilience/05-CircuitBreaker.md).

**Closed hierarchy (C# 15)** — A class marked `closed`: implicitly abstract, directly derivable only within the same assembly, so `switch` over its direct subtypes is exhaustive. Not transitive. See [11-ModernFeatures/09-CSharp15.md](11-ModernFeatures/09-CSharp15.md).

**Closure** — A function combined with the variables it captures from its enclosing scope. In C#, closures are implemented as a compiler-generated class holding the captured variables. See [Chapter 05 §04 — Closures](05-DelegatesEvents/04-Closures.md).

**CLR (Common Language Runtime)** — The .NET virtual machine: JIT compiler, garbage collector, type system, security model. .NET 10's CLR is called CoreCLR.

**Collection expression arguments (C# 15)** — A leading `with(...)` element in a collection expression that passes constructor arguments, e.g. `[with(StringComparer.OrdinalIgnoreCase), "a"]`. See [11-ModernFeatures/09-CSharp15.md](11-ModernFeatures/09-CSharp15.md).

**Constraint (generic)** — A `where T : ...` clause limiting what types a generic parameter accepts. Constraints unlock operations on T (e.g., `where T : IComparable<T>` lets you call `CompareTo`).

**CoreCLR** — The main .NET runtime (JIT, GC, type system) used by servers, desktop and — since .NET 11 — .NET MAUI. See [12-Runtime/01-CoreCLRArchitecture.md](12-Runtime/01-CoreCLRArchitecture.md).

**CORS (Cross-Origin Resource Sharing)** — Response headers that tell a browser which other origins may read a response. It relaxes a browser rule and is not access control. See [18-AspNetCore/16-CorsProxiesHeaders.md](18-AspNetCore/16-CorsProxiesHeaders.md).

**Cosmos DB** — Azure's globally distributed multi-model NoSQL database; partition key choice drives scale and cost. See [35-Azure/06-CosmosDB.md](35-Azure/06-CosmosDB.md).

**CQRS** — Command–Query Responsibility Segregation: separate models (and often paths) for writes and reads. A spectrum, from separate handlers to separate stores. See [36-BestPractices/18-CQRS.md](36-BestPractices/18-CQRS.md).

---

## D

**Dapper** — A lightweight micro-ORM that maps SQL results to objects with minimal overhead; you write the SQL. See [20-DataAndCaching/01-Dapper.md](20-DataAndCaching/01-Dapper.md).

**Data Protection** — ASP.NET Core's `IDataProtector` API: authenticated encryption with automatically managed, rotating keys, used for cookies, tokens and antiforgery. See [23-Security/08-DataProtection.md](23-Security/08-DataProtection.md).

**DATAS (Dynamically Adapting To Application Sizes)** — .NET 8+ GC mode that auto-tunes heap thresholds per workload. **Default in .NET 10**. See [Chapter 09 §02 — GC](09-MemoryPerformance/02-GarbageCollection.md).

**DbContext** — EF Core's unit of work: a session with the database that tracks entities and exposes `DbSet<T>`s. Scoped per request; not thread-safe. See [19-EFCore/01-DbContext.md](19-EFCore/01-DbContext.md).

**Deferred execution** — A LINQ query doesn't run when defined; it runs when enumerated. `Select`/`Where` are deferred; `ToList`/`Count` materialize.

**Delegate** — A type representing a method reference. Like a typed function pointer with multicast support. `Action`, `Func`, `Predicate` are predefined delegate types.

**DelegatingHandler** — An `HttpMessageHandler` in the `HttpClient` pipeline that can inspect/modify requests and responses — auth headers, logging, resilience. See [21-NetworkingHttp/04-DelegatingHandlers.md](21-NetworkingHttp/04-DelegatingHandlers.md).

**Dependency injection container** — `IServiceCollection` (registration) and `IServiceProvider` (resolution) from Microsoft.Extensions.DependencyInjection, with singleton/scoped/transient lifetimes. See [17-HostingDIConfig/02-DependencyInjection.md](17-HostingDIConfig/02-DependencyInjection.md).

**Domain event** — Something that happened in the domain (e.g. `OrderPlaced`) raised by an aggregate and handled in-process; contrast with integration events published to other services. See [36-BestPractices/19-DomainEvents.md](36-BestPractices/19-DomainEvents.md).

**dotnet-counters / dotnet-trace / dotnet-dump** — Cross-platform diagnostics CLI tools: live metrics, EventPipe traces, and process dumps (with SOS analysis). See [32-Performance/README.md](32-Performance/README.md).

---

## E

**Escape analysis** — JIT optimization (improved in .NET 10) that determines whether an object's references escape the method. Non-escaping objects can be allocated on the stack instead of the heap.

**ETag** — A version label for an HTTP resource. `If-None-Match` avoids a repeated download (304); `If-Match` prevents lost updates (412). See [18-AspNetCore/15-RestApiDetails.md](18-AspNetCore/15-RestApiDetails.md).

**EventPipe** — The cross-platform runtime event-tracing mechanism behind `dotnet-trace`, `dotnet-counters` and in-process `EventListener`s. See [32-Performance/09-ETW-EventPipe.md](32-Performance/09-ETW-EventPipe.md).

**Expression tree** — A data-structure representation of code, used by IQueryable providers (EF Core) to translate C# lambdas into SQL.

**Extension method (or member, C# 14)** — A method (or property, operator, static — C# 14) defined outside a type but called as if it were a member. Implemented via a static class with `this` parameter, or via `extension` blocks (C# 14).

---

## F

**Finalizer** — A method (`~ClassName()`) run by the GC just before reclaiming an object. Used to release unmanaged resources when `Dispose` was not called. Adds GC overhead; prefer `SafeHandle`.

**field keyword (C# 14)** — Contextual keyword inside a property accessor that refers to the compiler-generated backing field. Lets you add logic without declaring a backing field manually.

**FrozenDictionary / FrozenSet (.NET 8)** — Read-only, immutable hash collections optimized for very fast lookups after construction. Build them once; never modify.

---

## G

**Garbage Collector (GC)** — The runtime component that automatically reclaims unreachable heap memory. .NET's GC is generational, tracing, mostly stop-the-world. See [Chapter 09 §02 — GC](09-MemoryPerformance/02-GarbageCollection.md).

**Generation (GC)** — Heap partition by age: Gen0 (new), Gen1 (survived once), Gen2 (long-lived), LOH (≥85,000 bytes), POH (pinned).

**Generic** — A type or method parameterized over types: `List<T>`, `Dictionary<K,V>`, `static T Max<T>(...)`. Enables code reuse with type safety.

**Generic Host** — `Host.CreateApplicationBuilder` / `WebApplication.CreateBuilder`: wires DI, configuration, logging and app lifetime, and runs hosted services. See [17-HostingDIConfig/01-GenericHost.md](17-HostingDIConfig/01-GenericHost.md).

**gRPC** — HTTP/2-based RPC framework using Protocol Buffers contracts; strongly typed, fast, with streaming. See [21-NetworkingHttp/07-gRPC.md](21-NetworkingHttp/07-gRPC.md).

---

## H

**Health check** — An endpoint reporting instance health to orchestrators. Liveness checks only the process; readiness also checks dependencies. See [26-Observability/10-HealthChecks.md](26-Observability/10-HealthChecks.md).

**Heap** — Region of memory for reference-type instances and boxed values. Managed by the GC.

**Hedging** — Resilience strategy that sends additional parallel attempts when the first is slow and takes the first successful response — for idempotent, latency-sensitive calls. See [22-Resilience/07-Hedging.md](22-Resilience/07-Hedging.md).

**Hoisting** — Compiler operation that promotes a local variable to a field of a closure class so it can be captured by lambdas.

**HybridCache** — Two-level cache (in-memory L1 + distributed L2) with stampede protection and tag invalidation, in Microsoft.Extensions.Caching.Hybrid. See [20-DataAndCaching/05-HybridCache.md](20-DataAndCaching/05-HybridCache.md).

---

## I

**IAsyncDisposable** — Asynchronous variant: `ValueTask DisposeAsync()`. Use with `await using` for I/O-bound cleanup.

**ICU** — International Components for Unicode — the library modern .NET uses for culture data, sorting and casing on all platforms. Dropped in invariant-globalization mode. See [15-IO/08-Globalization.md](15-IO/08-Globalization.md).

**Idempotency** — An operation that can be applied many times with the same effect as once — required for safe retries and at-least-once messaging. See [24-Messaging/07-Patterns.md](24-Messaging/07-Patterns.md).

**IDisposable** — Interface with a single `Dispose()` method. The contract: callers invoke `Dispose()` (often via `using`) to release resources deterministically. See [Chapter 09 §03 — IDisposable](09-MemoryPerformance/03-IDisposable.md).

**IHttpClientFactory** — Creates `HttpClient` instances with pooled, rotated handlers (fixing socket exhaustion and stale DNS) and named/typed client configuration. See [21-NetworkingHttp/03-IHttpClientFactory.md](21-NetworkingHttp/03-IHttpClientFactory.md).

**IL (Intermediate Language)** — The platform-neutral bytecode produced by the C# compiler. Executed by the JIT (or compiled by AOT).

**ImmutableX** — Library collections (`System.Collections.Immutable`) that are persistent (operations return a new instance, sharing structure with the old).

**Interlocked** — Static class with atomic operations: `Increment`, `Decrement`, `CompareExchange`. Lock-free synchronization primitives.

**IOptions / IOptionsSnapshot / IOptionsMonitor** — The Options-pattern accessors: singleton read-once, scoped per-request, and singleton live-reloading with change notifications. See [17-HostingDIConfig/11-Options.md](17-HostingDIConfig/11-Options.md).

---

## J

**JIT (Just-In-Time compiler)** — Compiles IL to machine code on first method invocation. .NET has tiered JIT: Tier 0 (fast compile, slow code) → Tier 1 (optimized).

**JWT (JSON Web Token)** — A signed (optionally encrypted) token carrying claims, used as a bearer access token; validate issuer, audience, lifetime and signature. See [23-Security/03-JWT.md](23-Security/03-JWT.md).

---

## K

**Kestrel** — ASP.NET Core's cross-platform, high-performance HTTP server (HTTP/1.1, HTTP/2, HTTP/3), built on System.IO.Pipelines. See [18-AspNetCore/01-FirstApp.md](18-AspNetCore/01-FirstApp.md).

**Key Vault** — Azure's managed store for secrets, keys and certificates; accessed with managed identity and plugged into configuration. See [35-Azure/07-KeyVault.md](35-Azure/07-KeyVault.md).

**Keyed services** — DI registrations distinguished by a key (`AddKeyedSingleton`), resolved with `[FromKeyedServices(key)]` (.NET 8+). See [17-HostingDIConfig/05-Keyed.md](17-HostingDIConfig/05-Keyed.md).

---

## L

**Labeled break/continue (C# 15)** — `break label;` / `continue label;` targeting an outer labeled loop (or `switch` for `break`). See [11-ModernFeatures/09-CSharp15.md](11-ModernFeatures/09-CSharp15.md).

**LINQ (Language Integrated Query)** — Query syntax (`from x in xs where ... select ...`) and method syntax (`xs.Where(...).Select(...)`) for querying collections, databases, XML, etc.

**Liveness vs readiness** — Liveness: is the process alive (failure → restart). Readiness: can it serve traffic now (failure → stop routing). Mixing them causes restart storms. See [26-Observability/10-HealthChecks.md](26-Observability/10-HealthChecks.md).

**LOH (Large Object Heap)** — Heap partition for objects ≥85,000 bytes. Not compacted by default; expensive to allocate; collected only in Gen2.

---

## M

**Managed code** — Code executed under the CLR with GC, type safety, and exception handling.

**Managed identity** — An Entra ID identity assigned to an Azure resource so code authenticates to other Azure services without secrets (`DefaultAzureCredential`). See [35-Azure/01-OverviewAndIdentity.md](35-Azure/01-OverviewAndIdentity.md).

**MassTransit** — A .NET messaging framework abstracting brokers (RabbitMQ, Azure Service Bus, …) with consumers, sagas, retries and outbox support. See [24-Messaging/04-MassTransit.md](24-Messaging/04-MassTransit.md).

**MAUI (.NET Multi-platform App UI)** — Cross-platform native UI for Android, iOS, macOS and Windows from one C#/XAML codebase; successor to Xamarin.Forms. Runs on CoreCLR since .NET 11. See [28-MAUI/README.md](28-MAUI/README.md).

**Memory&lt;T&gt;** — Heap-friendly counterpart to `Span<T>`. Can be stored in fields and crossed `await` boundaries. See [Chapter 09 §06 — Memory](09-MemoryPerformance/06-Memory.md).

**Metadata (CLI)** — The tables in an assembly describing every type, member, signature and attribute — what reflection reads and what the runtime uses to lay out types. See [12-Runtime/05-Metadata.md](12-Runtime/05-Metadata.md).

**Microsoft.Testing.Platform (MTP)** — The modern, lightweight test-runner platform (replacing VSTest) where the test project itself is the runner; supported by xUnit v3, MSTest and NUnit. See [31-Testing/01-xUnit.md](31-Testing/01-xUnit.md).

**Middleware** — A component in the ASP.NET Core request pipeline that can handle a request and/or pass it to the next component; order matters. See [18-AspNetCore/05-Middleware.md](18-AspNetCore/05-Middleware.md).

**Migration (EF Core)** — A versioned, code-generated schema change (`dotnet ef migrations add`) applied with `database update` or SQL scripts/bundles. See [19-EFCore/05-Migrations.md](19-EFCore/05-Migrations.md).

**Minimal APIs** — ASP.NET Core's lightweight endpoint style (`app.MapGet(...)`) with lambda handlers, typed results and AOT-friendly source generation. See [18-AspNetCore/02-MinimalAPIs.md](18-AspNetCore/02-MinimalAPIs.md).

**Multi-tenancy** — Serving multiple customers from one deployment with isolation per row, schema, or database; tenant resolved once per request. See [36-BestPractices/21-MultiTenancy.md](36-BestPractices/21-MultiTenancy.md).

---

## N

**N+1 query problem** — Loading a list (1 query) and then lazily querying related data per item (N queries). Fix with `Include`, projection or split queries. See [19-EFCore/09-Performance.md](19-EFCore/09-Performance.md).

**Native AOT** — See AOT.

**NRT (Nullable Reference Types)** — C# 8+ feature where reference types are non-null by default. `string` is non-null, `string?` is nullable. Compiler flow analysis warns of nullability bugs. See [Chapter 10 §01 — NRT](10-AdvancedLanguage/01-NullableReferenceTypes.md).

---

## O

**Object initializer** — Syntax for setting properties on a freshly constructed object: `new Foo { X = 1, Y = 2 }`.

**OpenAPI** — Machine-readable HTTP API description (formerly Swagger). ASP.NET Core generates OpenAPI 3.1 (.NET 10) / 3.2 (.NET 11) documents. See [18-AspNetCore/10-OpenAPI.md](18-AspNetCore/10-OpenAPI.md).

**OpenTelemetry (OTel)** — The vendor-neutral standard and SDKs for traces, metrics and logs; .NET's `Activity`/`Meter`/`ILogger` APIs are its native instrumentation. See [26-Observability/07-OpenTelemetry.md](26-Observability/07-OpenTelemetry.md).

**Optimistic concurrency** — Detecting conflicting updates via a version/rowversion column instead of locking; EF Core throws `DbUpdateConcurrencyException` on conflict. See [19-EFCore/07-Concurrency.md](19-EFCore/07-Concurrency.md).

**Outbox pattern** — Writing outgoing messages to the database in the same transaction as the state change, then relaying them to the broker — no lost or phantom messages. See [24-Messaging/07-Patterns.md](24-Messaging/07-Patterns.md).

**Output caching** — Server-side caching of whole HTTP responses with policies, vary-by rules and tag-based invalidation (.NET 7+). See [20-DataAndCaching/06-OutputCaching.md](20-DataAndCaching/06-OutputCaching.md).

---

## P

**P/Invoke (Platform Invoke)** — Calling native (C/C++) functions from C# via `[DllImport]` or `[LibraryImport]`.

**Passkey** — A WebAuthn key pair that replaces a password: the private key stays with the user, the server stores the public key. Bound to a domain, so it can't be phished. See [23-Security/10-IdentityInDepth.md](23-Security/10-IdentityInDepth.md).

**Pattern matching** — Construct (`is`, `switch` expression) for testing a value's shape — type, properties, list contents. Hugely expanded since C# 7. See [Chapter 03 §09 — Pattern Matching](03-TypeSystem/09-PatternMatching.md).

**POH (Pinned Object Heap)** — .NET 5+ heap partition for objects that are pinned (e.g., during P/Invoke). Avoids fragmenting Gen0/1/2.

**Polly** — The .NET resilience library (v8 `ResiliencePipeline`): retry, circuit breaker, timeout, fallback, hedging, rate limiting. See [22-Resilience/02-Polly.md](22-Resilience/02-Polly.md).

**Primary constructor (C# 12)** — Class/struct syntax where constructor parameters live for the entire type body: `class Point(int x, int y) { ... }`.

**ProblemDetails** — RFC 9457 standard JSON error response (`type`, `title`, `status`, `detail`), produced by ASP.NET Core for errors and validation failures. See [18-AspNetCore/12-ProblemDetails.md](18-AspNetCore/12-ProblemDetails.md).

---

## R

**Rate limiting** — Restricting request throughput (fixed/sliding window, token bucket, concurrency) via ASP.NET Core's rate-limiting middleware. See [18-AspNetCore/14-RateLimiting.md](18-AspNetCore/14-RateLimiting.md).

**ReadyToRun (R2R)** — Precompiling IL to native code inside the assembly at publish time for faster startup, while keeping the JIT for later re-optimization. See [34-Deployment/06-ReadyToRun.md](34-Deployment/06-ReadyToRun.md).

**Record (C# 9)** — Reference type with synthesized value equality, `ToString`, copy ctor, deconstruction. **Record struct** (C# 10) is the value-type variant.

**ref struct** — A struct that can only live on the stack. `Span<T>` is the canonical example. Cannot be a field of a class, cannot escape via async/iterators.

**Reflection** — Inspecting types, methods, fields, attributes at runtime. See [Chapter 13](13-Reflection/README.md).

**Runtime async (.NET 11, preview)** — Moving async state-machine handling from compiler-generated classes into the runtime/JIT; opt in with `<Features>runtime-async=on</Features>`. See [11-ModernFeatures/10-DotNet11.md](11-ModernFeatures/10-DotNet11.md).

---

## S

**SafeHandle** — Abstract class for wrapping native handles with built-in finalization and ref-counting. Preferred over manual `IntPtr` + finalizer.

**Saga** — A long-running, multi-step business process across services coordinated by messages, with compensating actions instead of a distributed transaction. See [24-Messaging/07-Patterns.md](24-Messaging/07-Patterns.md).

**Sealed** — Modifier on a class (cannot be inherited) or method (cannot be overridden further). Helps JIT devirtualize calls.

**Security stamp** — A random value on an Identity user that changes with the password or second factor. Cookies and reset tokens contain it, so changing it makes them invalid. See [23-Security/10-IdentityInDepth.md](23-Security/10-IdentityInDepth.md).

**Service Bus (Azure)** — Azure's enterprise message broker with queues, topics/subscriptions, sessions, dead-lettering and transactions. See [35-Azure/04-ServiceBus.md](35-Azure/04-ServiceBus.md).

**Service defaults (Aspire)** — A shared project adding OpenTelemetry, health checks, service discovery and resilience to every service in an Aspire app. See [33-Aspire/03-ServiceDefaults.md](33-Aspire/03-ServiceDefaults.md).

**Service discovery** — Resolving logical service names (e.g. `https+http://catalog`) to real endpoints from configuration — used by Aspire and `HttpClient`. See [33-Aspire/04-ServiceDiscovery.md](33-Aspire/04-ServiceDiscovery.md).

**SignalR** — Real-time bidirectional messaging over WebSockets (with fallbacks) using hubs and connection groups. See [21-NetworkingHttp/08-SignalR.md](21-NetworkingHttp/08-SignalR.md).

**Source generator** — Compiler plugin that generates C# code at compile time. Use cases: JSON serialization, regex source-gen, dependency injection wiring.

**Span&lt;T&gt;** — Stack-only struct giving a typed view over contiguous memory (array, stackalloc, string slice). Allocation-free slicing.

**STS / LTS** — Support tiers: LTS (even releases, 3 years), STS (odd releases, 24 months since .NET 9). .NET 10 is LTS; .NET 11 is STS. See [11-ModernFeatures/10-DotNet11.md](11-ModernFeatures/10-DotNet11.md).

**SynchronizationContext** — Abstraction for "where should this continuation run?" UI frameworks have one (UI thread); ASP.NET Core does NOT.

---

## T

**Task** — Type representing an asynchronous operation. `Task<T>` returns a value; `Task` returns nothing.

**Testcontainers** — Library that starts real dependencies (databases, brokers) in throwaway Docker containers for integration tests. See [31-Testing/08-TestContainers.md](31-Testing/08-TestContainers.md).

**Tiered compilation** — .NET 3.0+ JIT optimization strategy: code starts at Tier 0 (fast compile), promotes to Tier 1 (fully optimized) once it's hot.

**TimeProvider** — The .NET 8+ abstraction over the clock and timers (`GetUtcNow`, `CreateTimer`), with `FakeTimeProvider` for tests. See [14-BCL/02-DateTimeAndTime.md](14-BCL/02-DateTimeAndTime.md).

**TOTP** — Time-based one-time password: the six-digit code of an authenticator app, calculated from a shared secret and the time. See [23-Security/10-IdentityInDepth.md](23-Security/10-IdentityInDepth.md).

**Trimming** — Build-time process that removes unreachable code from a published .NET app. Required for Native AOT; reduces deployment size.

**Tuple (ValueTuple)** — Lightweight value type carrying multiple values: `(int x, string y)`. Deconstructable: `var (a, b) = tuple;`.

---

## U

**Unboxing** — Extracting the value type from a boxed object. Requires the runtime type to match exactly.

**Union type (C# 15)** — A `union` declaration (`union Pet(Cat, Dog, Bird)`) whose value is exactly one of the listed case types; implicit conversions and exhaustive `switch`. Lowered to a struct with `object? Value`. See [11-ModernFeatures/09-CSharp15.md](11-ModernFeatures/09-CSharp15.md).

**Unmanaged code** — Native code (C/C++/assembly) not running under the CLR. Reached via P/Invoke.

**Unmanaged resource** — Memory, file handles, sockets, etc., allocated outside the GC's view. Released via `IDisposable` or finalizer.

**Using statement / declaration** — `using (var x = ...) { ... }` or `using var x = ...;` — calls `Dispose` at end of scope.

---

## V

**ValueTask** — Lightweight `Task` alternative for hot paths where most calls complete synchronously (e.g., cache hits). Don't await twice.

**Variance** — How generic type parameters relate when types are substituted. `IEnumerable<out T>` is covariant; `Action<in T>` is contravariant.

**Vertical slice architecture** — Organizing code by feature (request → handler → data) instead of by technical layer. See [36-BestPractices/20-VerticalSlices.md](36-BestPractices/20-VerticalSlices.md).

**volatile** — Field modifier preventing certain JIT/CPU reorderings of reads/writes. Use sparingly; `Interlocked` and `lock` are usually clearer.

**vtable (virtual method table)** — Runtime data structure mapping virtual method slots to actual implementations for a type. Drives runtime dispatch of `virtual`/`override` methods.

---

## W

**WebApplicationFactory** — Test helper that boots an ASP.NET Core app in memory with a `TestServer` and lets tests replace services. See [31-Testing/05-IntegrationTesting.md](31-Testing/05-IntegrationTesting.md).

**`with` expression (C# 9)** — Non-destructive mutation on a record: `var p2 = p with { X = 5 };` — returns a copy with X changed.

**Worker service** — A Generic Host console app template for long-running background services (Windows services, systemd units, containers). See [25-BackgroundProcessing/03-WorkerServices.md](25-BackgroundProcessing/03-WorkerServices.md).

**Worker thread** — Thread-pool thread used to run scheduled work, including async continuations.

**WPF / WinUI 3 / WinForms** — Windows desktop UI frameworks: WPF (XAML, MVVM, mature), WinUI 3 (modern Fluent, Windows App SDK), WinForms (designer-driven, simplest). See [29-Desktop/README.md](29-Desktop/README.md).
