# The C# & .NET Book — Beginner to Expert

> A comprehensive, self-contained reference for the **C# language and the .NET platform**, from "Hello, World" to runtime internals, ASP.NET Core, EF Core, cloud-native deployment and production operations. Current as of **C# 15 / .NET 11 (November 2026, STS)**. **.NET 10 (November 2025)** is the current **LTS** release.

This book is for:
- **Beginners** with no C# experience: start at Chapter 00 and read in order.
- **Intermediate developers** who want to fill gaps: jump to any chapter. Prerequisites are listed in each chapter's README.
- **Backend / full-stack engineers** building real applications: Part III covers hosting, ASP.NET Core, EF Core, caching, messaging, security, observability and UI frameworks.
- **Senior engineers** preparing for interviews or modernizing legacy codebases: Parts II and IV cover the depth most never reach, and [Chapter 37](37-Study/README.md) condenses everything for review.

Every concept includes:
- *What it is*, plus a mental model
- *Why it exists* (the problem it solves)
- *How it works under the hood* (IL, JIT, GC, runtime, protocols)
- Common patterns, gotchas and performance notes
- Drilling questions and coding problems with full solutions

---

## 📚 Table of Contents

### Part I — Language Foundations
- [Chapter 00 — Introduction](00-Introduction/README.md): what C# and .NET are, history and release cadence, runtimes, the SDK, your first program, a map of the ecosystem
- [Chapter 01 — Fundamentals](01-Fundamentals/README.md): variables, types, operators, control flow, methods, strings and formatting, arrays, exceptions
- [Chapter 02 — Object-Oriented Programming](02-OOP/README.md): classes, properties, inheritance, polymorphism, interfaces, primary constructors
- [Chapter 03 — The Type System](03-TypeSystem/README.md): value vs reference, structs, records, enums, tuples, nullable, pattern matching
- [Chapter 04 — Generics](04-Generics/README.md): generic types, constraints, variance, static abstract members, generic math
- [Chapter 05 — Delegates & Events](05-DelegatesEvents/README.md): delegates, lambdas, closures, events, expression trees
- [Chapter 06 — LINQ](06-LINQ/README.md): query syntax, deferred execution, standard and custom operators, IQueryable
- [Chapter 07 — Collections](07-Collections/README.md): Array, List, Dictionary, HashSet, PriorityQueue, immutable and frozen collections, specialized collections, equality

### Part II — Advanced Language & Runtime
- [Chapter 08 — Concurrency](08-Concurrency/README.md): async/await, Tasks, cancellation, locks, semaphores, channels, TPL, memory model, thread pool, ambient state and timers
- [Chapter 09 — Memory & Performance](09-MemoryPerformance/README.md): the GC (DATAS, containers), IDisposable, Span, Memory, ArrayPool, buffer writers, ref structs, unsafe, escape analysis
- [Chapter 10 — Advanced Language Features](10-AdvancedLanguage/README.md): NRT, deep patterns, records, collection expressions, raw and UTF-8 strings, interpolated handlers
- [Chapter 11 — Modern Features (Version by Version)](11-ModernFeatures/README.md): C# 7 → **C# 15** (union types, closed hierarchies, …), the .NET 10 runtime, **.NET 11**
- [Chapter 12 — The Runtime (CLR)](12-Runtime/README.md): CoreCLR architecture, the JIT (tiering, PGO), the runtime type system, assemblies and AssemblyLoadContext, metadata
- [Chapter 13 — Reflection & Metaprogramming](13-Reflection/README.md): reflection, `UnsafeAccessor`, attributes, `dynamic`, source generators
- [Chapter 14 — Base Class Library Essentials](14-BCL/README.md): numerics, date/time and `TimeProvider`, diagnostics (`Activity`, `Meter`, `Process`), cryptography
- [Chapter 15 — I/O, Serialization & Globalization](15-IO/README.md): files, streams, pipelines, System.Text.Json, XML, encodings, ICU and culture, choosing a serializer
- [Chapter 16 — Interop, Native AOT & Trimming](16-InteropAOT/README.md): P/Invoke and its internals, SafeHandle, COM, Native AOT, trimming

### Part III — Building Applications
- [Chapter 17 — Hosting, DI & Configuration](17-HostingDIConfig/README.md): the Generic Host, the DI container and lifetimes, IConfiguration, Options, validation, secrets
- [Chapter 18 — ASP.NET Core](18-AspNetCore/README.md): Minimal APIs, MVC, Razor Pages, middleware, routing, model binding, validation, filters, OpenAPI, ProblemDetails, rate limiting
- [Chapter 19 — Entity Framework Core](19-EFCore/README.md): DbContext, querying, change tracking, relationships, migrations, raw SQL, concurrency, performance, testing
- [Chapter 20 — Data Access & Caching](20-DataAndCaching/README.md): Dapper, ADO.NET, IMemoryCache, IDistributedCache, HybridCache, output caching
- [Chapter 21 — Networking & HTTP](21-NetworkingHttp/README.md): System.Net, HttpClient, IHttpClientFactory, handlers, auth, sockets, gRPC, SignalR, WebSockets
- [Chapter 22 — Resilience](22-Resilience/README.md): Polly v8, resilience pipelines, retry, circuit breaker, timeout, hedging, HTTP resilience
- [Chapter 23 — Identity & Security](23-Security/README.md): authn vs authz, ASP.NET Core Identity, JWT, OAuth/OIDC, cookies, policies, claims, Data Protection, antiforgery
- [Chapter 24 — Messaging](24-Messaging/README.md): `Channel<T>`, background queues, RabbitMQ, MassTransit, Azure Service Bus, Kafka, outbox/inbox patterns
- [Chapter 25 — Background Processing](25-BackgroundProcessing/README.md): hosted services, BackgroundService, workers, queued work, scheduling, Hangfire, Quartz.NET
- [Chapter 26 — Observability](26-Observability/README.md): ILogger, providers, Serilog, metrics, activities/tracing, OpenTelemetry, health checks
- [Chapter 27 — Blazor](27-Blazor/README.md): render modes, components, events, forms, routing, lifecycle, state, JS interop, performance, auth, testing
- [Chapter 28 — .NET MAUI](28-MAUI/README.md): XAML, layouts, controls, navigation, MVVM, DI, platform code, Blazor Hybrid, performance
- [Chapter 29 — Desktop](29-Desktop/README.md): WPF, WinUI 3, WinForms, Avalonia, performance, packaging

### Part IV — Quality, Tooling & Shipping
- [Chapter 30 — Build & Tooling](30-BuildTooling/README.md): dotnet CLI, csproj, NuGet, MSBuild, Roslyn analyzers, EditorConfig, debugging
- [Chapter 31 — Testing](31-Testing/README.md): xUnit (v3), NUnit/MSTest, mocking, assertions, integration tests, property-based testing, Testcontainers, bUnit, strategy
- [Chapter 32 — Performance & Diagnostics](32-Performance/README.md): methodology, BenchmarkDotNet, dotnet-counters/trace/dump/gcdump, PerfView, VS and JetBrains profilers, EventPipe, common wins
- [Chapter 33 — .NET Aspire](33-Aspire/README.md): the AppHost app model, service defaults, service discovery, integrations, dashboard, configuration, deployment, testing
- [Chapter 34 — Deployment](34-Deployment/README.md): publish modes, Docker, chiseled images, Kubernetes, Helm, ReadyToRun, CI/CD
- [Chapter 35 — .NET on Azure](35-Azure/README.md): managed identity, App Service, Functions, Service Bus, Blob Storage, Cosmos DB, Key Vault, Event Grid/Hubs, App Configuration, Application Insights
- [Chapter 36 — Best Practices, Idioms & Architecture](36-BestPractices/README.md): naming, guidelines, API design, async/collection idioms, SOLID, patterns, DI, error handling, equality, plus solution layout, DDD, CQRS, vertical slices, multi-tenancy, feature flags, versioning

### 🎯 Interview Prep
- **[Chapter 37 — Interview Study Set](37-Study/README.md)**: the whole book condensed into ~45 scannable topic files built for review, not learning. Each has a **30-second answer**, comparison tables, **traps**, likely questions and a senior-level extra, and most have a matching `-Coding.md` of predict-the-output / find-the-bug drills. It also includes [RapidFire](37-Study/RapidFire.md) (400+ one-line Q&A) and a [CheatSheet](37-Study/CheatSheet.md) for the morning of. **Start here if you have days, not weeks.**

### Reference
- [GLOSSARY](GLOSSARY.md): every term defined, both language and platform
- [INDEX](INDEX.md): find any topic fast
- [JavaForCSharpDevs](JavaForCSharpDevs/README.md): a companion guide to Java (and Spring) for C# developers

---

## 🛣️ Learning Paths

### Absolute beginner (0 → working developer, ~8–10 weeks)
1. Chapter 00 (Introduction): 2 days
2. Chapter 01 (Fundamentals): 1 week
3. Chapter 02 (OOP): 2 weeks
4. Chapter 03 (Type System): 1 week
5. Chapter 06 (LINQ basics) + Chapter 07 (Collections): 1 week
6. Chapter 08, first half (async/await fundamentals): 1 week
7. Chapter 17 (Hosting & DI) + Chapter 18 (ASP.NET Core, first half): 2 weeks, to build a first real web API

### Java/C++ developer learning C# (~3 weeks)
- Skim 01 (Fundamentals) for syntax differences.
- Read 02 (OOP), 03 (Type System) and 04 (Generics) carefully, because the semantics differ (reified generics, value types, properties).
- Read 08 (Concurrency) and 09 (Memory). async/await and ref structs are unique to C#.
- Read Chapter 11 (Modern Features) for a tour of what's new. [JavaForCSharpDevs](JavaForCSharpDevs/README.md) is the mirror-image guide.

### "I know C#, I'm new to the .NET ecosystem" (~4–5 weeks)
1. Chapter 00 (files 06–10: the platform) and Chapter 12 (Runtime, skim): 2 days
2. Chapter 17 (Hosting, DI & Configuration): 3 days
3. Chapter 18 (ASP.NET Core): 1 week
4. Chapter 19 (EF Core) + Chapter 20 (Data & Caching): 1 week
5. Chapter 26 (Observability) + Chapter 22 (Resilience): 4 days
6. Chapter 31 (Testing): 3 days
7. Chapter 33 (Aspire) + Chapter 34 (Deployment): to compose and ship

### Senior backend developer moving to .NET (~2 weeks)
- Skim 00, 17 for foundations.
- Deep dive 18 (ASP.NET Core), 19 (EF Core), 21 (HTTP/gRPC).
- Read 24 (Messaging), 25 (Background Processing), 22 (Resilience), 26 (Observability).
- Read 33 (Aspire) and 34 (Deployment) to compose and ship. Then 36 Part B (architecture).
- Practice with the coding problems in each chapter's `Coding.md`.

### Mobile / desktop developer (~3 weeks)
- Chapter 27 (Blazor) for web and hybrid UI.
- Chapter 28 (MAUI) for cross-platform mobile.
- Chapter 29 (Desktop) for Windows.
- Refer back to Chapter 17 (DI works the same everywhere) and Chapter 08 (async on UI threads).

### Performance / runtime enthusiast (~3 weeks)
- Chapter 12 (Runtime), read deeply, then Chapter 09 (Memory & Performance).
- Chapter 08 (Concurrency, especially 16–19: memory model, thread pool).
- Chapter 16 (Native AOT & Trimming) and Chapter 32 (Performance & Diagnostics).

### Cloud-native / DevOps focus (~3 weeks)
- Chapter 17 (Configuration and secrets), Chapter 26 (Observability), Chapter 22 (Resilience).
- Chapter 33 (Aspire), Chapter 34 (Deployment), Chapter 35 (Azure).

### Preparing for a senior C#/.NET interview (~1 week)
**Use [Chapter 37 — Interview Study Set](37-Study/README.md).** It's the whole book condensed for review, with a 7-day plan, and it's self-contained.

- Days 1–2: language core (type system, OOP, generics, delegates, LINQ, collections, equality, modern C#)
- Day 3: **concurrency & async**. It's weighted heaviest, because it usually dominates.
- Days 4–6: the .NET platform (runtime, DI, ASP.NET Core, EF Core, caching, HTTP, resilience, security, observability, messaging, deployment) and architecture
- Day 7: breadth (strings, reflection, I/O, testing, interop, BCL, client-side, Azure), coding patterns, behavioral
- Morning of: [CheatSheet](37-Study/CheatSheet.md) + [RapidFire](37-Study/RapidFire.md)

### Just want the latest features (~1 day)
- [Chapter 11 §09 — C# 15](11-ModernFeatures/09-CSharp15.md) and [§10 — .NET 11](11-ModernFeatures/10-DotNet11.md) for the newest release.
- [§07 — C# 14](11-ModernFeatures/07-CSharp14.md) and [§08 — .NET 10 runtime](11-ModernFeatures/08-DotNet10Runtime.md) for the current LTS.

---

## 📋 Each Chapter Contains

Every chapter folder follows the same layout:

```
NN-ChapterName/
├── README.md             ← chapter overview: what's inside, prerequisites, learning objectives
├── 01-SubTopic1.md       ← deep dive #1
├── 02-SubTopic2.md       ← deep dive #2
├── ...                   ← (typically 5–19 sub-files)
├── Questions.md          ← Q&A drill
└── Coding.md             ← coding problems with solutions
```

**Sub-files** are structured uniformly:
1. *What it is*, plus a mental model
2. *Why it exists*
3. *Syntax + minimal example*
4. *Deep mechanics* (under the hood)
5. *Common patterns + idioms*
6. *Gotchas and pitfalls*
7. *Performance notes*
8. *When to use / when to avoid*

---

## 🎯 Conventions

- **Code samples** target **C# 15 / .NET 11** where they use the newest features. Most samples work unchanged on **.NET 10 (LTS)**. Version requirements are stated wherever a feature is newer than .NET 8. Older syntax is shown only when discussing history.
- **Preview and experimental** features (for example C# 15's memory-safety rules, .NET 11 runtime async) are labelled as such. Don't ship them without reading the current docs.
- ASP.NET Core examples use **Minimal APIs** unless MVC is the point. EF Core examples use **EF Core 10/11**. Containers are **Linux x64** unless Windows is the point.
- `csharp` code blocks are runnable unless marked with `// ⚠` (a deliberate bug) or shown as fragments.
- "Trap" / "Common bugs" sections call out the bugs interviewers love to ask about.
- `<details><summary>Solution</summary>` blocks hide answers, so try the problem first.
- Each file can be read on its own, but earlier chapters are prerequisites for later ones.

---

## ✍️ About This Book

This book began as a modernized, much-expanded take on the community-favorite "C# Notes For Professionals" (written for C# 7 in 2017). It now covers every language version from C# 7 through **C# 15** and has absorbed a companion book on the **.NET platform**: the runtime, the BCL, hosting and DI, ASP.NET Core, EF Core, data and caching, networking, resilience, security, messaging, background processing, observability, Blazor, MAUI, desktop, Aspire, deployment and Azure. The two are interleaved, so the language feature and the platform feature that uses it sit next to each other.

The book is **opinionated about quality**. Claims are checked against the official C# language specification and "What's new" pages, the .NET API reference and release notes, and the dotnet/csharplang, dotnet/runtime and dotnet/aspnetcore GitHub repositories. Where official documentation disagrees with common practice, both are presented. Where a feature is preview or experimental, it's labelled.

Read in order, jump around, drill the questions, whatever fits how you learn. The goal is for you to finish knowing C# and .NET as well as anyone you'll work with.

Now go open [Chapter 00](00-Introduction/README.md) and start.
