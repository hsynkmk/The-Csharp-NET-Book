# Chapter 37 — C# / .NET Interview Study Set

> The whole book (the C# language **and** the .NET platform) condensed into a set you can review in **about a week**. It's self-contained: you only need this folder. **Multithreading is weighted heaviest**, because it usually dominates C#/.NET interviews, but everything important is here, from the type system to ASP.NET Core, EF Core, cloud deployment and system design.

---

## How the files are organized

Most topics have **two** files:
- **`NN-Topic.md`**: the concepts, in a scannable format.
- **`NN-Topic-Coding.md`**: **"what's the output / find the bug / fix this"** questions with hidden answers. Interviews love these.

Every concept file follows the same structure:
1. **⚡ 30-second answer**: what to say out loud first.
2. **Core mechanics**: the bullets and the minimum code that matter.
3. **Comparison tables**: the side-by-sides interviewers ask for.
4. **🪤 Traps & gotchas**: the wrong-answer pitfalls, often with find-the-bug snippets.
5. **❓ Likely questions**: crisp Q→A you can fire back.
6. **🎓 Senior Extra**: the internals and judgment calls that separate a *correct* answer from a *senior* one.

The aim: **know the ⚡30-second answer and the 🪤traps for every file**, and **work the `-Coding.md` questions**, because predicting output and finding bugs is what most interviews actually test. Each file ends with a `→ Deeper:` link to the full chapter, for when something doesn't stick.

---

## Quick reference (use daily + morning-of)

| File | Use |
|---|---|
| [RapidFire.md](RapidFire.md) | **400+** one-line Q&A to memorize and self-quiz. Part 1 covers the language and concurrency; Part 2 covers the platform, area by area. |
| [CheatSheet.md](CheatSheet.md) | Last-minute scan: every comparison table, the top traps, power phrases, the answer protocol, STAR. |

---

## Topic map (most rows also have a `-Coding.md`)

### C# Language
| # | Concepts | Coding |
|---|---|---|
| 01 | [TypeSystem](01-TypeSystem.md): value/reference, **boxing**, struct/class/record, nullable | [Coding](01-TypeSystem-Coding.md) |
| 02 | [OOP](02-OOP.md): **override vs new**, abstract vs interface, access, sealed | [Coding](02-OOP-Coding.md) |
| 03a | [Generics](03a-Generics.md): constraints, **variance**, JIT specialization, generic math | [Coding](03a-Generics-Coding.md) |
| 03b | [Delegates-Events](03b-Delegates-Events.md): **closures**, events & leaks, expression trees | [Coding](03b-Delegates-Events-Coding.md) |
| 04 | [LINQ](04-LINQ.md): **deferred execution**, IEnumerable vs IQueryable, N+1 | [Coding](04-LINQ-Coding.md) |
| 05 | [Collections](05-Collections.md): **Dictionary internals**, Big-O, concurrent/frozen | [Coding](05-Collections-Coding.md) |
| 06 | [Equality](06-Equality.md): **Equals/GetHashCode**, records, comparers | [Coding](06-Equality-Coding.md) |
| 07 | [Exceptions-Idioms](07-Exceptions-Idioms.md): try-pattern, defensive code, anti-patterns | [Coding](07-Exceptions-Idioms-Coding.md) |
| 08a | [AdvancedLanguage](08a-AdvancedLanguage.md): **records**, pattern matching, NRT, `required` | [Coding](08a-AdvancedLanguage-Coding.md) |
| 08b | [CSharpVersionHistory](08b-CSharpVersionHistory.md): C# 7 → **C# 15** (unions, closed hierarchies) + .NET 10/11 | [Coding](08b-CSharpVersionHistory-Coding.md) |

### Concurrency & Async (**heaviest emphasis**)
| # | Concepts | Coding |
|---|---|---|
| 09 | [Threading-and-Tasks](09-Threading-and-Tasks.md): thread vs Task, **thread pool**, WhenAll | [Coding](09-Threading-and-Tasks-Coding.md) |
| 10 | [AsyncAwait](10-AsyncAwait.md): **state machine**, ValueTask, ConfigureAwait, deadlocks, runtime async | [Coding](10-AsyncAwait-Coding.md) |
| 11 | [Synchronization-and-MemoryModel](11-Synchronization-and-MemoryModel.md): lock/**Interlocked**/volatile, deadlocks | [Coding](11-Synchronization-and-MemoryModel-Coding.md) |
| 12 | [Concurrent-Parallel-AsyncBugs](12-Concurrent-Parallel-AsyncBugs.md): **Channels**, TPL, **classic async bugs** | [Coding](12-Concurrent-Parallel-AsyncBugs-Coding.md) |
| 13 | [MemoryAndGC](13-MemoryAndGC.md): **GC generations/LOH**, IDisposable, **leaks** | [Coding](13-MemoryAndGC-Coding.md) |

### .NET Platform
| # | Concepts | Coding |
|---|---|---|
| 14 | [Runtime-CLR-JIT](14-Runtime-CLR-JIT.md): **JIT/tiered/PGO/AOT**, GC modes, assemblies, type loading | [Coding](14-Runtime-CLR-JIT-Coding.md) |
| 15 | [DI-Hosting-Config](15-DI-Hosting-Config.md): **lifetimes + captive dependency**, IOptions, configuration layering, secrets | [Coding](15-DI-Hosting-Config-Coding.md) |
| 16 | [AspNetCore](16-AspNetCore.md): **middleware ordering**, Minimal vs MVC, filters, validation, OpenAPI | [Coding](16-AspNetCore-Coding.md) |
| 17 | [EFCore](17-EFCore.md): DbContext=UoW, tracking, **N+1**, migrations, concurrency | [Coding](17-EFCore-Coding.md) |
| 18a | [DataAccess-Caching](18a-DataAccess-Caching.md): Dapper/ADO.NET, IMemoryCache, **HybridCache**, output caching | [Coding](18-Caching-Resilience-Http-Coding.md) |
| 18b | [Http-gRPC-SignalR](18b-Http-gRPC-SignalR.md): **IHttpClientFactory**, handlers, gRPC, SignalR, WebSockets | [Coding](18-Caching-Resilience-Http-Coding.md) |
| 18c | [Resilience](18c-Resilience.md): **retry/backoff/jitter**, circuit breaker, timeouts, hedging, Polly v8 | [Coding](18-Caching-Resilience-Http-Coding.md) |
| 19 | [Security-Auth](19-Security-Auth.md): **authn vs authz**, JWT, OAuth/OIDC, cookies, CSRF, Data Protection, crypto | [Coding](19-Security-Auth-Coding.md) |
| 20a | [Observability](20a-Observability.md): logs/metrics/traces, **OpenTelemetry**, health checks | [Coding](20-Observability-Messaging-Background-Coding.md) |
| 20b | [Messaging](20b-Messaging.md): brokers, MassTransit, **outbox/inbox**, idempotency, ordering | [Coding](20-Observability-Messaging-Background-Coding.md) |
| 20c | [BackgroundProcessing](20c-BackgroundProcessing.md): **BackgroundService**, queues, scheduling, Hangfire/Quartz | [Coding](20-Observability-Messaging-Background-Coding.md) |
| 21a | [Aspire-Deployment](21a-Aspire-Deployment.md): Aspire app model, publish modes, **Docker/K8s**, CI/CD | [Coding](21-Deployment-Perf-Tooling-Coding.md) |
| 21b | [Performance-Tooling](21b-Performance-Tooling.md): BenchmarkDotNet, **counters/trace/dump**, common wins | [Coding](21-Deployment-Perf-Tooling-Coding.md) |

### Architecture, Coding, Design, Behavioral
| # | Concepts | Coding |
|---|---|---|
| 22 | [Architecture-Patterns](22-Architecture-Patterns.md): **SOLID**, GoF, Clean/vertical slices, CQRS, DDD, anti-patterns | [Coding](22-Architecture-Patterns-Coding.md) |
| 23 | [CodingPatterns](23-CodingPatterns.md): trees, two-pointer, **multithreaded problems** | [Coding](23-CodingPatterns-Coding.md) |
| 24 | [SystemDesign-and-Behavioral](24-SystemDesign-and-Behavioral.md): design checklist + **STAR** | [Coding](24-SystemDesign-and-Behavioral-Coding.md) |

### Breadth topics: asked less often, but missing them shows gaps
| # | Concepts | Coding |
|---|---|---|
| 25 | [Fundamentals-Strings](25-Fundamentals-Strings.md): **strings/StringBuilder**, `ref`/`out`/`in`, `throw` vs `throw ex` | [Coding](25-Fundamentals-Strings-Coding.md) |
| 26 | [Reflection-Metaprogramming](26-Reflection-Metaprogramming.md): attributes, `dynamic`, **source generators** | [Coding](26-Reflection-Metaprogramming-Coding.md) |
| 27 | [IO-Serialization](27-IO-Serialization.md): streams, **System.Text.Json**, encoding, **culture traps** | [Coding](27-IO-Serialization-Coding.md) |
| 28 | [Testing](28-Testing.md): **xUnit lifecycle**, mocking & seams, WebApplicationFactory, Testcontainers, strategy | — |
| 29 | [Interop-and-BuildTooling](29-Interop-and-BuildTooling.md): P/Invoke, SafeHandle, **Native AOT**, csproj | — |
| 30 | [Platform-Overview](30-Platform-Overview.md): what .NET is, history, **LTS/STS**, runtimes, SDK vs runtime | — |
| 31 | [BCL-Essentials](31-BCL-Essentials.md): strings, numerics, collections, I/O, **date/time & TimeProvider**, diagnostics, crypto | — |
| 32 | [ClientSide](32-ClientSide.md): **Blazor render modes**, MAUI, WPF/WinUI/WinForms | — |
| 33 | [Azure](33-Azure.md): **managed identity**, App Service, Functions, Service Bus, Storage, Cosmos DB, Key Vault | — |

---

## Study plan (7 days)

| Day | Focus | Files (read the concept file, then work its `-Coding`) |
|---|---|---|
| **1** | C# language core | 01, 02, 03a, 03b, 04 |
| **2** | Language core, continued | 05, 06, 07, 08a, 08b |
| **3** | **Concurrency & async (the big one)** | 09–13 |
| **4** | Runtime + building services | 30, 14, 15, 16, 17 |
| **5** | Data, HTTP, resilience, security | 18a, 18b, 18c, 19, 31 |
| **6** | Operating services + architecture | 20a, 20b, 20c, 21a, 21b, 22 |
| **7** | Breadth + coding + behavioral, then the quick-refs | 25–29, 32, 33, 23, 24, RapidFire, CheatSheet |

> **Short on time?** Days 1–3 plus `CheatSheet.md` and `RapidFire.md` cover most of what gets asked in a C#-focused interview. For a **backend .NET** role, add day 4 and day 5. Topics **25–33** are breadth insurance: they rarely open an interview, but not having an answer for "how do you test this?", "why is reflection slow?" or "how does your app authenticate to Azure without secrets?" reads as a gap.

**Each day**: read the concept files → re-read the **⚡30-second answers** and **🪤traps** → **work the matching `-Coding.md`** (cover the answer, predict, reveal) → self-quiz with RapidFire. Memorize the *mental model* and the *traps*, not code verbatim.

---

## ⏰ Morning-of (90-minute final skim)

1. **CheatSheet.md** (15 min): all the tables and power phrases.
2. **RapidFire.md** (30 min): answer every question out loud and star the misses.
3. **Concurrency traps + coding** (30 min): re-skim the 🪤 sections of files **10, 11, 12** and their `-Coding` files (deadlock, async void, race, `lock` vs `Interlocked` vs `volatile`).
4. **15 min**: your 5 STAR stories ([24](24-SystemDesign-and-Behavioral.md)).

---

## How to talk in the interview (always)

- **Restate** the question → **clarify** assumptions → **think out loud** → answer the *direct* question first, then add depth.
- "X vs Y": one-sentence difference → when to use each → a trap.
- Code: state the **approach + Big-O** before typing, and verify with an example afterwards.
- Don't bluff internals. Reason aloud and state your assumptions.
- Know what's current: **C# 15 / .NET 11** (November 2026, STS) is the newest release; **.NET 10** is the current LTS.

> Go-deeper links point back to the full chapters in `../`, but you don't need them. This folder is complete.
