# Java for C# Developers — A Delta Guide

> You already know C# and .NET. This book teaches you **Java + Spring Boot** by covering **only what's different**. No "what is a variable", no "what is a class" — just the deltas, the traps, and the C#→Java translation tables. Current as of **Java 25 LTS (September 2025)** and **Spring Boot 3.5**.

This is the companion to the [C# Book](../README.md). Where the C# book teaches from scratch, this one assumes you can read C# fluently and asks one question on every page: **"How is this different in Java?"**

---

## Who this is for

- A C#/.NET developer who needs to read, write, or review Java + Spring Boot code.
- Someone prepping for a Java interview who already thinks in OOP, generics, async, and DI.
- A polyglot who wants the 20% of Java that isn't obvious from knowing C#.

If you *don't* know C#, read the [C# Book](../README.md) first — this guide constantly says "like X in C#, but…".

---

## The mental model: how the two worlds line up

| C# / .NET | Java / JVM | Notes |
|---|---|---|
| CLR (Common Language Runtime) | JVM (Java Virtual Machine) | Both are managed, GC'd, JIT-compiled VMs |
| IL (Intermediate Language) | Bytecode | What the compiler emits |
| BCL (Base Class Library) | JDK class library (`java.*`, `javax.*`) | The standard library |
| .NET SDK | JDK (Java Development Kit) | Compiler + tools + libraries |
| `dotnet` CLI | `java` / `javac` + Maven/Gradle | Build + run |
| NuGet | Maven Central | Package registry |
| `.csproj` / MSBuild | `pom.xml` (Maven) / `build.gradle` (Gradle) | Build files |
| ASP.NET Core | Spring Boot (Spring MVC / WebFlux) | Web framework |
| Entity Framework Core | JPA / Hibernate (+ Spring Data) | ORM |
| `Microsoft.Extensions.DependencyInjection` | Spring IoC container | DI |
| xUnit / NUnit + Moq | JUnit 5 + Mockito | Testing |
| Polly | Resilience4j | Resilience |
| Serilog / OpenTelemetry | Micrometer + Actuator + SLF4J/Logback | Observability |

---

## 📚 Table of Contents

### The Language (maps 1:1 to the C# book chapters)

| # | File | Maps to C# chapter | Biggest delta |
|---|---|---|---|
| — | [00-CheatSheet.md](00-CheatSheet.md) | (all) | The master C#→Java translation table |
| 01 | [01-Platform.md](01-Platform.md) | [00-Introduction](../00-Introduction/README.md) | JVM, bytecode, JDK, `javac`, packages, modules |
| 02 | [02-Fundamentals.md](02-Fundamentals.md) | [01-Fundamentals](../01-Fundamentals/README.md) | **Checked exceptions**, no `decimal`, primitives |
| 03 | [03-OOP.md](03-OOP.md) | [02-OOP](../02-OOP/README.md) | **No properties**, package-private default, `final` |
| 04 | [04-TypeSystem.md](04-TypeSystem.md) | [03-TypeSystem](../03-TypeSystem/README.md) | **No structs**, autoboxing, rich enums, `Optional` |
| 05 | [05-Generics.md](05-Generics.md) | [04-Generics](../04-Generics/README.md) | **Type erasure**, wildcards vs `in`/`out` |
| 06 | [06-Lambdas-FunctionalInterfaces.md](06-Lambdas-FunctionalInterfaces.md) | [05-DelegatesEvents](../05-DelegatesEvents/README.md) | Functional interfaces, method refs, **no events** |
| 07 | [07-Streams.md](07-Streams.md) | [06-LINQ](../06-LINQ/README.md) | Stream API, `Collectors`, **no query syntax** |
| 08 | [08-Collections.md](08-Collections.md) | [07-Collections](../07-Collections/README.md) | `equals`/`hashCode`, `Comparator`, interfaces |
| 09 | [09-Concurrency.md](09-Concurrency.md) | [08-Concurrency](../08-Concurrency/README.md) | **No async/await → virtual threads** |
| 10 | [10-MemoryPerformance.md](10-MemoryPerformance.md) | [09-MemoryPerformance](../09-MemoryPerformance/README.md) | GC, try-with-resources, no `Span`/`stackalloc` |
| 11 | [11-AdvancedLanguage.md](11-AdvancedLanguage.md) | [10-AdvancedLanguage](../10-AdvancedLanguage/README.md) | Records, sealed, pattern switch, text blocks |
| 12 | [12-ModernJava.md](12-ModernJava.md) | [11-ModernFeatures](../11-ModernFeatures/README.md) | Version history Java 8 → 25 |
| 13 | [13-Reflection-Annotations.md](13-Reflection-Annotations.md) | [12-Reflection](../13-Reflection/README.md) | Annotations vs attributes, APT vs source gen |
| 14 | [14-IO-Serialization.md](14-IO-Serialization.md) | [13-IO](../15-IO/README.md) | `java.nio`, **Jackson** (no built-in JSON) |
| 15 | [15-InteropNative.md](15-InteropNative.md) | [14-InteropAOT](../16-InteropAOT/README.md) | JNI + Panama/FFM, GraalVM Native Image |
| 16 | [16-BuildTooling.md](16-BuildTooling.md) | [15-BuildTooling](../30-BuildTooling/README.md) | **Maven & Gradle** |
| 17 | [17-Testing.md](17-Testing.md) | [16-Testing](../31-Testing/README.md) | **JUnit 5 + Mockito** |
| 18 | [18-BestPractices.md](18-BestPractices.md) | [17-BestPractices](../36-BestPractices/README.md) | camelCase methods, Optional, Effective Java |

### The Spring Ecosystem (maps to the `.NET platform` topics in [18-Study](../37-Study/README.md))

| # | File | Maps to | Biggest delta |
|---|---|---|---|
| — | [Spring/README.md](Spring/README.md) | (overview) | Spring vs ASP.NET Core mental model |
| 01 | [Spring/01-DI-IoC.md](Spring/01-DI-IoC.md) | DI-Hosting-Config | Beans, scopes, component scanning |
| 02 | [Spring/02-SpringBoot-Web.md](Spring/02-SpringBoot-Web.md) | AspNetCore | Controllers, filters/interceptors, WebFlux |
| 03 | [Spring/03-SpringData-JPA.md](Spring/03-SpringData-JPA.md) | EFCore | JPA/Hibernate, repositories, N+1 |
| 04 | [Spring/04-Security.md](Spring/04-Security.md) | Security-Auth | Filter chain, JWT, OAuth2 |
| 05 | [Spring/05-Caching-Resilience-Http.md](Spring/05-Caching-Resilience-Http.md) | Caching-Resilience-Http | `@Cacheable`, Resilience4j, `RestClient` |
| 06 | [Spring/06-Observability-Messaging-Background.md](Spring/06-Observability-Messaging-Background.md) | Observability-Messaging | Actuator/Micrometer, Kafka, `@Scheduled` |
| 07 | [Spring/07-Config-Deployment.md](Spring/07-Config-Deployment.md) | Deployment-Perf | `application.yml`, profiles, fat JAR, Docker |

### Appendices & reference

| File | Covers | Biggest delta |
|---|---|---|
| [Appendix-DateTime.md](Appendix-DateTime.md) | Date & time | `DateTime`/`TimeSpan` → **`java.time`** (`Instant`, `LocalDate`, `Duration`/`Period`) |
| [GLOSSARY.md](GLOSSARY.md) | Terminology | Every Java/JVM/Spring term with its C# analog |
| [00-CheatSheet.md](00-CheatSheet.md) | Lookup | The master keyword/type/API translation table |

---

## 🛣️ Learning path (C# dev → productive in Java + Spring, ~2-3 days)

**Day 1 — the language deltas that bite immediately:**
1. [00-CheatSheet](00-CheatSheet.md) — skim the whole thing once.
2. [02-Fundamentals](02-Fundamentals.md) — checked exceptions, primitives, no `decimal`.
3. [03-OOP](03-OOP.md) — no properties, access defaults, `final`.
4. [04-TypeSystem](04-TypeSystem.md) — no structs, autoboxing traps, enums, `Optional`.
5. [05-Generics](05-Generics.md) — type erasure (the single biggest "wait, what?").

**Day 2 — the everyday APIs and concurrency:**
6. [06-Lambdas](06-Lambdas-FunctionalInterfaces.md) + [07-Streams](07-Streams.md) + [08-Collections](08-Collections.md).
7. [09-Concurrency](09-Concurrency.md) — virtual threads replace your async/await instincts.
8. [11-AdvancedLanguage](11-AdvancedLanguage.md) + [12-ModernJava](12-ModernJava.md).

**Day 3 — the ecosystem you'll actually ship:**
9. [16-BuildTooling](16-BuildTooling.md) + [17-Testing](17-Testing.md).
10. [Spring/01-DI-IoC](Spring/01-DI-IoC.md) → [02-Web](Spring/02-SpringBoot-Web.md) → [03-Data-JPA](Spring/03-SpringData-JPA.md).
11. Skim the rest of `Spring/` as you hit those topics on the job.

---

## 📋 How each file is structured

Every language file uses the same scannable layout:

1. **⚡ TL;DR** — the 3-5 biggest differences, up front.
2. **C# → Java mapping table** — the side-by-side reference.
3. **✅ Same as C#** — what transfers unchanged (so you can skip it).
4. **🔀 Key differences** — deep dives, with **C# and Java code side by side**.
5. **🪤 Traps for C# developers** — what bites people coming from C#.
6. **🎯 Idiom shift** — naming/convention changes.

Code blocks are labeled `// C#` and `// Java`. Cross-links point back to the full C# treatment of any shared concept.

---

## 🎯 Conventions

- Java samples target **Java 25 / Spring Boot 3.5**. Older syntax appears only when discussing history.
- "It's the same" is stated explicitly and briefly — the value here is the *differences*, so we don't pad.
- When Java has *no* equivalent for a C# feature (e.g. `decimal`, value types, `async`/`await`, extension methods), that's called out as a first-class fact, with the idiomatic workaround.

Start with the [Cheat Sheet](00-CheatSheet.md).
