# The Master C# → Java Cheat Sheet

> One page to keep open while you read the rest. Every keyword, type, and API a C# developer reaches for, and its Java equivalent. Deep dives live in the numbered chapters; this is the lookup table.

---

## Keywords & language constructs

| C# | Java | Notes |
|---|---|---|
| `var` | `var` | Java 10+, **locals only** (not fields/params/returns) |
| `dynamic` | *(none)* | No dynamic typing; use generics/reflection |
| `const` | `static final` | True compile-time constant inlining is automatic for primitives/`String` |
| `readonly` (field) | `final` (field) | Same idea |
| `using` (statement) | try-with-resources `try (var x = ...)` | Needs `AutoCloseable` |
| `using` (directive) | `import` | `import static` ≈ `using static` |
| `namespace` | `package` | Folder structure **must** match the package |
| `:` (inherit/implement) | `extends` / `implements` | Two separate keywords |
| `override` | `@Override` | An **annotation**, optional but recommended |
| `virtual` | *(default)* | Java methods are virtual by default |
| `sealed` (method/class, no-override) | `final` | `final` class/method = "can't override/extend" |
| `closed class` (C# 15 restricted hierarchy) | `sealed ... permits` | Java's `sealed` = restricted hierarchy (Java 17+); C#'s `sealed` = Java's `final` |
| `abstract` | `abstract` | Same |
| `static` | `static` | Same |
| `partial` | *(none)* | No partial classes |
| `record` | `record` | Both are immutable data carriers (Java 16+) |
| `struct` | *(none)* | No value types (Project Valhalla, future) |
| `enum` | `enum` | Java enums are **full classes** (much richer) |
| `interface` | `interface` | `default`/`static` methods supported |
| `delegate` | *functional interface* | e.g. `Function<T,R>`, or custom `@FunctionalInterface` |
| `event` | *(none)* | Use listener lists / `Observer` / libraries |
| `=>` (lambda) | `->` | Different arrow |
| `=>` (expression body) | *(none)* | Java has no expression-bodied members |
| `?.` (null-conditional) | *(none)* | Use `Optional` or explicit null checks |
| `??` / `??=` | *(none)* | Use `Optional.orElse`, `Objects.requireNonNullElse`, ternary |
| `!` (null-forgiving) | *(none)* | N/A — no nullable reference type analysis |
| `nameof(x)` | *(none)* | No equivalent (string literal or reflection) |
| `is` (pattern) | `instanceof` (pattern, Java 16+) | `if (o instanceof String s)` |
| `switch` expression | `switch` expression (Java 14+) | `case X x -> ...`, arrow form |
| `goto` | *(none)* | Use labeled `break`/`continue` |
| `unsafe` / `fixed` / `stackalloc` | *(none)* | Use FFM API (`MemorySegment`) for native memory |
| `checked`/`unchecked` (overflow) | *(none)* | Integer overflow always wraps silently; use `Math.*Exact` |
| `extension methods` | *(none)* | Use static helper methods / `static import` |
| `params` | varargs `T...` | `void f(int... xs)` |
| `out` / `ref` / `in` params | *(none)* | Return a record/array; Java is pass-by-value only |
| `yield return` | *(none)* | Implement `Iterator`, or use `Stream` |
| `async` / `await` | *(none)* | `CompletableFuture` + **virtual threads** (Java 21+) |
| `nint`/`nuint` | *(none)* | N/A |
| top-level statements | compact source files (Java 25, JEP 512) | `void main() { ... }` in a file |
| `global using` | *(none)* | No global imports |
| target-typed `new()` | `var` (diamond `<>`) | `var list = new ArrayList<String>();` |
| collection expr `[1,2,3]` | `List.of(1,2,3)` | No literal array/collection syntax beyond `{}` for arrays |

---

## Types

| C# | Java primitive | Java wrapper | Notes |
|---|---|---|---|
| `bool` | `boolean` | `Boolean` | |
| `byte` (0..255, unsigned) | `byte` (**signed**, -128..127) | `Byte` | ⚠ Java `byte` is signed |
| `sbyte` | `byte` | `Byte` | Java has no unsigned bytes |
| `short` | `short` | `Short` | |
| `ushort`/`uint`/`ulong` | *(none)* | — | **No unsigned integers** (except `char`); use `Integer.toUnsignedLong` etc. |
| `int` | `int` | `Integer` | |
| `long` | `long` | `Long` | |
| `float` | `float` | `Float` | |
| `double` | `double` | `Double` | |
| `decimal` | *(none)* | `BigDecimal` | ⚠ **No `decimal` primitive** — use `BigDecimal` for money |
| `char` | `char` (UTF-16, **unsigned 16-bit**) | `Character` | |
| `string` | — | `String` | Immutable, reference type |
| `object` | — | `Object` | |
| `int?` (Nullable<T>) | *(none)* | `Integer` (already nullable) | Wrapper types are nullable; primitives are not |
| `T[]` | `T[]` | — | Arrays are covariant (runtime `ArrayStoreException`) |
| `(int, string)` tuple | *(none)* | `record`, `Map.Entry`, or library | No built-in tuples |
| `dynamic` | *(none)* | — | |
| `DateTime`/`DateTimeOffset` | — | `java.time.LocalDateTime` / `OffsetDateTime` / `Instant` | `java.time` ≈ NodaTime |
| `TimeSpan` | — | `java.time.Duration` | |
| `Guid` | — | `java.util.UUID` | |

---

## Standard library: BCL → JDK

| .NET (BCL) | Java (JDK) |
|---|---|
| `Console.WriteLine` | `System.out.println` |
| `string.Format` / interpolation `$"{x}"` | `String.format` / `"%s".formatted(x)` (no interpolation) |
| `StringBuilder` | `StringBuilder` |
| `List<T>` | `ArrayList<T>` (impl) / `List<T>` (interface) |
| `Dictionary<K,V>` | `HashMap<K,V>` / `Map<K,V>` |
| `HashSet<T>` | `HashSet<T>` / `Set<T>` |
| `Queue<T>` | `ArrayDeque<T>` / `Queue<T>` |
| `Stack<T>` | `ArrayDeque<T>` (use as stack) |
| `LinkedList<T>` | `LinkedList<T>` |
| `SortedDictionary` / `SortedSet` | `TreeMap` / `TreeSet` |
| `ConcurrentDictionary` | `ConcurrentHashMap` |
| `ReadOnlyCollection` / `ImmutableList` | `List.copyOf` / `Collections.unmodifiableList` |
| `IEnumerable<T>` | `Iterable<T>` / `Stream<T>` |
| `IEquatable<T>.Equals` / `GetHashCode` | `equals(Object)` / `hashCode()` |
| `IComparable<T>.CompareTo` | `Comparable<T>.compareTo` |
| `IComparer<T>` | `Comparator<T>` |
| `IDisposable.Dispose` | `AutoCloseable.close` |
| `Func<T,R>` | `Function<T,R>` |
| `Func<R>` | `Supplier<R>` |
| `Action<T>` | `Consumer<T>` |
| `Action` | `Runnable` |
| `Predicate<T>` | `Predicate<T>` |
| `Func<T1,T2,R>` | `BiFunction<T1,T2,R>` |
| `Task` / `Task<T>` | `Future<T>` / `CompletableFuture<T>` |
| `CancellationToken` | *(no built-in)* — `Thread.interrupt()` / explicit flag |
| `System.Text.Json` | Jackson (`ObjectMapper`) / Gson — **not in JDK** |
| `HttpClient` | `java.net.http.HttpClient` (JDK 11+) / Spring `RestClient` |
| `Regex` | `java.util.regex.Pattern` / `Matcher` |
| `Math` | `Math` / `StrictMath` |
| `Random` | `java.util.Random` / `RandomGenerator` |
| `Environment` | `System.getenv` / `System.getProperty` |
| `Activator.CreateInstance` | `Class.getDeclaredConstructor().newInstance()` |
| `typeof(T)` | `T.class` |
| `obj.GetType()` | `obj.getClass()` |
| `nameof` | *(none)* |

---

## LINQ → Stream (quick map; full version in [07-Streams](07-Streams.md))

| LINQ | Stream |
|---|---|
| `.Where(predicate)` | `.filter(predicate)` |
| `.Select(f)` | `.map(f)` |
| `.SelectMany(f)` | `.flatMap(f)` |
| `.OrderBy(k)` | `.sorted(Comparator.comparing(k))` |
| `.GroupBy(k)` | `.collect(groupingBy(k))` |
| `.First()` / `.FirstOrDefault()` | `.findFirst().orElseThrow()` / `.findFirst().orElse(null)` |
| `.Any(p)` | `.anyMatch(p)` |
| `.All(p)` | `.allMatch(p)` |
| `.Count()` | `.count()` |
| `.Sum()` | `.mapToInt(...).sum()` |
| `.ToList()` | `.toList()` (Java 16+) / `.collect(toList())` |
| `.Distinct()` | `.distinct()` |
| `.Take(n)` / `.Skip(n)` | `.limit(n)` / `.skip(n)` |
| `.Aggregate(seed, f)` | `.reduce(seed, f)` |

---

## Naming conventions (this is muscle-memory you must retrain)

| Thing | C# | Java |
|---|---|---|
| Method | `PascalCase` | `camelCase` |
| Property/getter | `PascalCase` property | `getXxx()` / `setXxx()` / `isXxx()` |
| Local variable / parameter | `camelCase` | `camelCase` |
| Private field | `_camelCase` | `camelCase` (no underscore) |
| Constant | `PascalCase` | `ALL_CAPS_SNAKE` |
| Class / interface / enum / record | `PascalCase` | `PascalCase` |
| Interface | `IFoo` (`I` prefix) | `Foo` (**no `I` prefix**) |
| Type parameter | `T`, `TKey` | `T`, `K`, `V`, `E` (single letters) |
| Package / namespace | `Company.Product.Feature` | `com.company.product.feature` (lowercase) |
| Source file | any name | **must match the public class name** |

---

## Ecosystem map

| .NET | Java |
|---|---|
| ASP.NET Core | Spring Boot (Spring MVC / WebFlux) |
| Minimal APIs | Spring MVC `@RestController` (or WebFlux fn routing) |
| Entity Framework Core | JPA / Hibernate + Spring Data JPA |
| `Microsoft.Extensions.DependencyInjection` | Spring IoC container |
| `IConfiguration` / `appsettings.json` / `IOptions<T>` | `@ConfigurationProperties` / `application.yml` |
| `ILogger` | SLF4J (`Logger`) + Logback |
| Serilog | Logback / Log4j2 |
| OpenTelemetry / `Metrics` | Micrometer + Spring Boot Actuator |
| Polly | Resilience4j |
| AutoMapper | MapStruct |
| FluentValidation | Bean Validation (`jakarta.validation`, `@Valid`) |
| MediatR | Spring `ApplicationEventPublisher` / Spring Modulith |
| MassTransit / NServiceBus | Spring for Apache Kafka / Spring AMQP |
| xUnit / NUnit | JUnit 5 |
| Moq / NSubstitute | Mockito |
| FluentAssertions | AssertJ |
| BenchmarkDotNet | JMH |
| `dotnet test` | `mvn test` / `gradle test` |
| Native AOT | GraalVM Native Image |
| `dotnet publish` (self-contained) | fat/uber JAR (Spring Boot) |
| Lombok equivalent? (records/source gen) | **Lombok** (`@Data`, `@Builder`) — very common |

---

→ Start the deep dives: [01-Platform.md](01-Platform.md)
