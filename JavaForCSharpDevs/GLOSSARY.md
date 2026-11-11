# Glossary — Java & Spring terms for C# developers

Every Java/JVM/Spring term you'll meet that doesn't exist (or means something different) in C#/.NET. Each entry gives the **C# analog** and links to the chapter with the full treatment. For the keyword/API lookup table, see the [Cheat Sheet](00-CheatSheet.md).

---

## A

**Actuator** — Spring Boot module exposing production endpoints (`/actuator/health`, `/metrics`, `/prometheus`). C# analog: health checks + diagnostic middleware. See [Spring/06](Spring/06-Observability-Messaging-Background.md).

**Annotation** — Metadata attached to code (`@Override`, `@Service`). C# analog: an **attribute**. Unlike attributes, annotations have a **retention policy** (source/class/runtime) and only `RUNTIME` ones are visible to reflection. See [13-Reflection-Annotations](13-Reflection-Annotations.md).

**Annotation processor (APT)** — Compile-time tool that reads annotations and generates source (Lombok, MapStruct). C# analog: **Roslyn source generator**. See [13](13-Reflection-Annotations.md).

**AssertJ** — Fluent assertion library (`assertThat(x).isEqualTo(y)`). C# analog: **FluentAssertions**. See [17-Testing](17-Testing.md).

**Autoboxing** — Automatic conversion between a primitive (`int`) and its wrapper (`Integer`). C# analog: **boxing**, but Java does it implicitly both ways — and the `Integer` cache makes `==` unreliable. See [04-TypeSystem](04-TypeSystem.md).

---

## B

**Bean** — Any object managed by the Spring IoC container. C# analog: a **service** registered in DI. See [Spring/01](Spring/01-DI-IoC.md).

**Bean Validation (Jakarta Validation)** — Annotation-driven validation (`@NotNull`, `@Size`, `@Email`) triggered by `@Valid`. C# analog: **DataAnnotations** / FluentValidation. See [Spring/02](Spring/02-SpringBoot-Web.md).

**BigDecimal** — Arbitrary-precision decimal for money/exact math. C# analog: **`decimal`** (which Java lacks as a primitive). Needs method calls (`.add`, `.multiply`) — no operator overloading. See [02-Fundamentals](02-Fundamentals.md).

**BOM (Bill of Materials)** — A POM that centralizes dependency versions (e.g. Spring Boot's). C# analog: **central package management** (`Directory.Packages.props`). See [16-BuildTooling](16-BuildTooling.md).

**Bytecode** — The portable instruction set `javac` emits, run by the JVM. C# analog: **IL (Intermediate Language)**. See [01-Platform](01-Platform.md).

---

## C

**Checked exception** — An exception the compiler forces you to catch or declare with `throws`. **No C# equivalent** — C# exceptions are all unchecked. See [02-Fundamentals](02-Fundamentals.md).

**Classpath** — The list of locations (JARs, dirs) the JVM searches for classes at runtime. C# analog: assembly **probing paths** / loaded assemblies. See [01-Platform](01-Platform.md).

**`CompletableFuture<T>`** — Composable async result with combinators (`thenApply`, `allOf`). C# analog: **`Task<T>`**. See [09-Concurrency](09-Concurrency.md).

**Component scanning** — Spring discovering beans by scanning packages for stereotype annotations. C# analog: there isn't one — you register services explicitly in `Program.cs`. See [Spring/01](Spring/01-DI-IoC.md).

**`@ControllerAdvice`** — Global cross-controller exception/handling hook. C# analog: **exception-handling middleware** / `ProblemDetails`. See [Spring/02](Spring/02-SpringBoot-Web.md).

---

## D

**Diamond operator (`<>`)** — Lets the compiler infer generic type args: `new ArrayList<>()`. C# analog: **target-typed `new()`**. See [00-CheatSheet](00-CheatSheet.md).

**`Duration`** — Machine-time span (seconds/nanos). C# analog: **`TimeSpan`** (elapsed sense). Contrast with `Period`. See [Appendix-DateTime](Appendix-DateTime.md).

---

## E

**`equals`/`hashCode`** — The pair of `Object` methods defining value equality and hash bucketing; must be overridden together. C# analog: **`Equals` + `GetHashCode`** (and `IEquatable<T>`). Records generate both. See [08-Collections](08-Collections.md).

**Erasure** — see *Type erasure*.

**`ExecutorService`** — A thread pool / task executor. C# analog: the **`ThreadPool`** / TPL scheduler. `Executors.newVirtualThreadPerTaskExecutor()` is the virtual-thread model. See [09-Concurrency](09-Concurrency.md).

---

## F

**Fat JAR (uber JAR)** — A single executable JAR bundling your code + all dependencies + an embedded server. C# analog: a **self-contained `dotnet publish`**. See [Spring/07](Spring/07-Config-Deployment.md).

**FFM API (Foreign Function & Memory)** — `java.lang.foreign` for calling native code and managing off-heap memory. C# analog: **P/Invoke + `Span`/`Marshal`**. See [15-InteropNative](15-InteropNative.md).

**Functional interface** — An interface with exactly one abstract method (SAM); the target type of a lambda. C# analog: a **delegate** type (`Func`/`Action`). See [06-Lambdas](06-Lambdas-FunctionalInterfaces.md).

---

## G

**Gradle** — Build tool with a Kotlin/Groovy DSL, task DAG, incremental builds. C# analog: **MSBuild** (more flexible). See [16-BuildTooling](16-BuildTooling.md).

**GraalVM Native Image** — Ahead-of-time compiler producing a standalone native executable. C# analog: **Native AOT**. See [15-InteropNative](15-InteropNative.md).

---

## H

**Hibernate** — The dominant JPA implementation (ORM). C# analog: the **EF Core** engine. See [Spring/03](Spring/03-SpringData-JPA.md).

---

## I

**`Instant`** — A point on the UTC timeline (epoch-based). C# analog: **`DateTime.UtcNow`** / a Unix timestamp; store this. See [Appendix-DateTime](Appendix-DateTime.md).

**IoC container** — Spring's bean factory / application context that constructs and injects your object graph. C# analog: the **DI container** (`IServiceProvider`). See [Spring/01](Spring/01-DI-IoC.md).

---

## J

**JAR (Java ARchive)** — A zip of compiled classes + resources; the unit of distribution. C# analog: a **`.dll` assembly** (a JAR can also be executable). See [01-Platform](01-Platform.md).

**Jackson** — The de-facto JSON library (`ObjectMapper`); not in the JDK. C# analog: **`System.Text.Json`**. See [14-IO-Serialization](14-IO-Serialization.md).

**`javac` / `java`** — The compiler and the launcher. C# analog: **Roslyn** (`csc`) and the **`dotnet`/runtime** host. See [01-Platform](01-Platform.md).

**JDK (Java Development Kit)** — Compiler + tools + class library + JRE. C# analog: the **.NET SDK**. See [01-Platform](01-Platform.md).

**JEP (JDK Enhancement Proposal)** — The process/document for a JDK feature. C# analog: a **C# language proposal / feature spec**. See [12-ModernJava](12-ModernJava.md).

**JMH (Java Microbenchmark Harness)** — The standard micro-benchmarking tool. C# analog: **BenchmarkDotNet**. See [10-MemoryPerformance](10-MemoryPerformance.md).

**JPA (Jakarta Persistence API)** — The ORM specification (Hibernate implements it). C# analog: **EF Core** as a concept. See [Spring/03](Spring/03-SpringData-JPA.md).

**JPMS (Java Platform Module System)** — Optional module system (`module-info.java`); often skipped in favor of the classpath. C# analog: loosely, **assemblies** + `InternalsVisibleTo`. See [12-ModernJava](12-ModernJava.md).

**JPQL** — Object-oriented query language over JPA entities. C# analog: **LINQ-to-Entities** (but string-based, not expression trees). See [Spring/03](Spring/03-SpringData-JPA.md).

**JUnit 5 (Jupiter)** — The standard test framework (`@Test`). C# analog: **xUnit / NUnit**. See [17-Testing](17-Testing.md).

**JVM (Java Virtual Machine)** — The managed runtime: GC, JIT, type system. C# analog: the **CLR**. See [01-Platform](01-Platform.md).

---

## L

**Lombok** — Annotation processor that generates getters/setters/builders/constructors at compile time. C# analog: **auto-properties + records + `with`** rolled into a library. See [18-BestPractices](18-BestPractices.md).

---

## M

**Maven** — XML-based, convention-driven build tool (`pom.xml`) with a fixed lifecycle. C# analog: **MSBuild + `.csproj`** (more rigid). See [16-BuildTooling](16-BuildTooling.md).

**Maven Central** — The primary public artifact repository. C# analog: **NuGet.org**. See [16-BuildTooling](16-BuildTooling.md).

**MDC (Mapped Diagnostic Context)** — Per-thread key/value map injected into log lines (trace IDs, etc.). C# analog: **`ILogger.BeginScope`** / logging scopes. See [Spring/06](Spring/06-Observability-Messaging-Background.md).

**Micrometer** — Metrics facade shipping to Prometheus/OTLP. C# analog: **`System.Diagnostics.Metrics`** / OpenTelemetry Metrics. See [Spring/06](Spring/06-Observability-Messaging-Background.md).

**Mockito** — Mocking framework (`mock`, `when`, `verify`). C# analog: **Moq / NSubstitute**. See [17-Testing](17-Testing.md).

**`Mono`/`Flux`** — Reactive publishers for 0..1 / 0..N values (Project Reactor, WebFlux). C# analog: **`Task<T>`** / **`IAsyncEnumerable<T>`**. See [Spring/02](Spring/02-SpringBoot-Web.md).

---

## O

**`Optional<T>`** — Container for a maybe-absent value; the idiom for "no null" returns. C# analog: **nullable reference types** (`T?`) — but a real object, not compiler analysis. See [04-TypeSystem](04-TypeSystem.md), [18-BestPractices](18-BestPractices.md).

**`OffsetDateTime` / `ZonedDateTime`** — Date+time with a fixed offset / a full time zone (DST-aware). C# analog: **`DateTimeOffset`** / NodaTime's `ZonedDateTime`. See [Appendix-DateTime](Appendix-DateTime.md).

---

## P

**Package** — Namespace whose name **must** match the folder structure. C# analog: a **namespace** (but folder-enforced, lowercase, reverse-domain). See [01-Platform](01-Platform.md).

**Package-private** — Default access (no modifier): visible within the same package. **No C# equivalent** (closest: `internal`, but that's assembly-wide). See [03-OOP](03-OOP.md).

**PECS (Producer Extends, Consumer Super)** — Mnemonic for wildcard variance (`? extends T` / `? super T`). C# analog: **`out`/`in`** variance, but declared at use-site, not on the type. See [05-Generics](05-Generics.md).

**`Period`** — Calendar-based span (years/months/days). C# analog: **`TimeSpan`** in its calendar sense (Java separates this from `Duration`). See [Appendix-DateTime](Appendix-DateTime.md).

**POM (`pom.xml`)** — Maven's project/build file. C# analog: the **`.csproj`**. See [16-BuildTooling](16-BuildTooling.md).

**Proxy (Spring AOP)** — Generated wrapper (JDK dynamic proxy / CGLIB) that implements `@Transactional`, `@Cacheable`, `@Async`. C# analog: **DI interceptors / dynamic proxies**. The "self-invocation bypasses it" trap appears throughout. See [13-Reflection-Annotations](13-Reflection-Annotations.md).

---

## R

**Record** — Immutable data carrier with generated `equals`/`hashCode`/`toString`/accessors. C# analog: **`record`** — but no `with` expression, accessors are `name()` not `Name`. See [11-AdvancedLanguage](11-AdvancedLanguage.md).

**Repository (Spring Data)** — Interface (`JpaRepository<T,ID>`) whose implementation Spring generates; queries come from method names. C# analog: a **`DbSet<T>`** wrapped in the repository pattern. See [Spring/03](Spring/03-SpringData-JPA.md).

**Resilience4j** — Retry/circuit-breaker/rate-limiter library. C# analog: **Polly**. See [Spring/05](Spring/05-Caching-Resilience-Http.md).

**`RestClient` / `WebClient`** — Synchronous / reactive HTTP clients. C# analog: **`HttpClient` / `IHttpClientFactory`**. See [Spring/05](Spring/05-Caching-Resilience-Http.md).

**`@RestController`** — Web controller returning serialized bodies. C# analog: **`[ApiController]`**. See [Spring/02](Spring/02-SpringBoot-Web.md).

---

## S

**SAM type** — see *Functional interface*.

**Scoped value** — Immutable, dynamically-scoped context value (Java 25). C# analog: **`AsyncLocal<T>`** (but immutable). See [12-ModernJava](12-ModernJava.md).

**Sealed type** — `sealed interface ... permits A, B` — a restricted (closed) hierarchy. C# analog: **C# 15 `closed` classes** (and `union` types) (not C#'s `sealed` = "no inherit", which is Java's `final`). See [11-AdvancedLanguage](11-AdvancedLanguage.md).

**`Serializable`** — Marker interface for Java's built-in binary serialization (legacy, avoid). C# analog: **`[Serializable]` + `BinaryFormatter`** (also discouraged). See [14-IO-Serialization](14-IO-Serialization.md).

**SLF4J** — Logging facade (Logback/Log4j2 implement it). C# analog: **`ILogger`** + a provider. See [18-BestPractices](18-BestPractices.md).

**Spring Boot** — Convention-over-configuration framework: starters + auto-configuration + embedded server. C# analog: **ASP.NET Core** (+ generic host). See [Spring/README](Spring/README.md).

**Starter** — A curated dependency bundle (`spring-boot-starter-web`). C# analog: a **meta-package**. See [Spring/README](Spring/README.md).

**Stereotype annotation** — `@Component`/`@Service`/`@Repository`/`@Controller` marking a class as a bean. C# analog: the service registration call. See [Spring/01](Spring/01-DI-IoC.md).

**Stream** — Lazy pipeline over a sequence (`filter`/`map`/`collect`). C# analog: **LINQ-to-objects** (`IEnumerable<T>` + operators) — but single-use, method-only. See [07-Streams](07-Streams.md).

**Structured concurrency** — `StructuredTaskScope` to fan out subtasks as a unit with cancellation (Java 25). C# analog: `Task.WhenAll` with proper scoping/cancellation. See [09-Concurrency](09-Concurrency.md).

---

## T

**Testcontainers** — Library that runs real dependencies (Postgres, Kafka) in Docker for tests. C# analog: **Testcontainers for .NET** (same project family, same idea). See [17-Testing](17-Testing.md) and [31-Testing/08-TestContainers.md](../31-Testing/08-TestContainers.md).

**Text block** — Multi-line string literal (`"""..."""`). C# analog: **raw string literals** — but **no interpolation**. See [11-AdvancedLanguage](11-AdvancedLanguage.md).

**`@Transactional`** — Declarative transaction boundary (proxy-based). C# analog: a `TransactionScope` / EF `SaveChanges` boundary. See [Spring/03](Spring/03-SpringData-JPA.md).

**Try-with-resources** — `try (var x = ...)` auto-closing `AutoCloseable` resources. C# analog: **`using`** + `IDisposable`. See [10-MemoryPerformance](10-MemoryPerformance.md).

**Type erasure** — Generics are compile-time only; type args are removed at runtime (`List<String>` ≡ `List` at runtime). **No C# equivalent** — C# reifies generics. The source of "no `new T()`", boxing in collections, and `TypeReference`. See [05-Generics](05-Generics.md).

---

## V

**`var`** — Local-only type inference (Java 10+). C# analog: **`var`** — but Java's is locals-only and is *not* `dynamic`. See [00-CheatSheet](00-CheatSheet.md).

**Varargs (`T...`)** — Variable-length argument list. C# analog: **`params`**. See [00-CheatSheet](00-CheatSheet.md).

**Virtual thread** — Lightweight JVM-scheduled thread (Java 21+); millions can run, blocking is cheap. C# analog: the scalability of **`async`/`await`** — achieved by writing plain blocking code instead. See [09-Concurrency](09-Concurrency.md).

---

## W

**WebFlux** — Spring's reactive, non-blocking web stack (`Mono`/`Flux`). C# analog: a fully async/reactive pipeline. Contrast with Spring MVC (servlet/blocking). See [Spring/02](Spring/02-SpringBoot-Web.md).

**Wildcard (`? extends` / `? super`)** — Use-site variance on a generic parameter. C# analog: **`out`/`in`** (declaration-site). See *PECS* and [05-Generics](05-Generics.md).

---

← Back to the [guide home](README.md) · keyword lookup: [Cheat Sheet](00-CheatSheet.md)
