# 18 — Best Practices & Idioms

> Maps to C# [17-BestPractices](../36-BestPractices/README.md). The conventions, naming, and idioms that make Java code look *native* — plus the canonical reference, *Effective Java*.

---

## ⚡ TL;DR

1. **Naming muscle-memory:** `camelCase` methods, `getX()/setX()/isX()` accessors, `ALL_CAPS` constants, **no `I` prefix** on interfaces, **no `_` prefix** on fields. (Full table in [00-CheatSheet](00-CheatSheet.md).)
2. **`Optional` for "maybe absent" return values** — but not for fields or parameters. It's the idiomatic "no null" signal.
3. **Favor immutability:** `final` fields, `record`s for data, `List.of`/unmodifiable collections. Constructor injection over field injection.
4. **Exceptions:** prefer **unchecked** for programming errors; use checked only when the caller can meaningfully recover. Don't swallow `InterruptedException`. (See [02-Fundamentals](02-Fundamentals.md), [09-Concurrency](09-Concurrency.md).)
5. **The book to read is *Effective Java* (Bloch)** — it's the Java equivalent of "Framework Design Guidelines" + "C# in Depth" rolled together. **Lombok** is widely used to cut boilerplate.

---

## C# → Java idiom mapping

| C# idiom | Java idiom |
|---|---|
| `PascalCase` methods | `camelCase` methods |
| Auto-properties `{ get; set; }` | `getX()`/`setX()` (or records, or Lombok `@Data`) |
| `_field` private naming | `field` (no underscore) |
| `IFoo` interface | `Foo` (no prefix); impl often `FooImpl` |
| `const`/`static readonly` | `static final` (`ALL_CAPS`) |
| `null` returns | `Optional<T>` returns |
| `??`/`?.` null handling | `Optional` / `Objects.requireNonNullElse` |
| guard `ArgumentNullException` | `Objects.requireNonNull(x, "msg")` |
| `string.IsNullOrEmpty` | `s == null || s.isBlank()` / Apache Commons `StringUtils` |
| `nameof(x)` | *(none)* — string literal |
| `record` for DTOs | `record` for DTOs |
| extension method helpers | static utility class + `static import` |
| `var` everywhere | `var` for locals where it aids readability |
| `async`/`await` everywhere | blocking + virtual threads (see [09-Concurrency](09-Concurrency.md)) |

---

## ✅ Same as C#

- SOLID, DRY, composition-over-inheritance, dependency injection, small focused classes.
- Fail fast, validate inputs at boundaries, immutability where practical.
- Meaningful names, small methods, minimize mutable shared state.
- Code style enforced by tooling (Checkstyle/Spotless/PMD ≈ EditorConfig/analyzers/StyleCop).

---

## 🔀 Key differences (the idioms that signal "native Java")

### 1. Naming — retrain the reflexes

```java
// Java
public interface PaymentGateway { }                 // no 'I' prefix
public class StripePaymentGateway implements PaymentGateway { }

public class Order {
    private static final int MAX_ITEMS = 100;        // ALL_CAPS constant
    private BigDecimal totalAmount;                   // camelCase field, no underscore

    public BigDecimal getTotalAmount() { return totalAmount; }   // getter
    public boolean isPaid() { return paid; }                     // boolean uses 'is'
}
```

`PascalCase` only for types; everything callable is `camelCase`. Getters/setters are real
methods (no language-level properties — see [03-OOP](03-OOP.md)).

### 2. `Optional` instead of returning `null`

```csharp
// C#
public User? FindUser(int id) => ...;     // nullable reference type
```

```java
// Java
public Optional<User> findUser(long id) { ... }

// caller
findUser(1L)
    .map(User::name)
    .orElse("unknown");
findUser(1L).ifPresentOrElse(this::render, this::renderNotFound);
```

Rules of thumb (from *Effective Java*): **return** `Optional` for "might be absent"; **don't**
use `Optional` for fields, parameters, or collection elements (return an empty collection
instead of `Optional<List>`). Never call `.get()` without checking — use `orElse`/`orElseThrow`.

### 3. Null-safety helpers

```java
import static java.util.Objects.*;

void register(User user) {
    requireNonNull(user, "user must not be null");        // guard (≈ ArgumentNullException)
    this.name = requireNonNullElse(user.name(), "anon");  // ≈ ?? default
}
```

Java has no nullable-reference-type static analysis like C# 8 NRT. Tools fill the gap:
**JSpecify** `@Nullable`/`@NonNull` annotations (the emerging standard) + NullAway/IDE
inspections. Treat them as advisory, not compiler-enforced.

### 4. Immutability and data classes

```java
// records for immutable data (see 11-AdvancedLanguage)
public record Money(BigDecimal amount, Currency currency) {
    public Money {                                   // compact ctor validation
        requireNonNull(amount); requireNonNull(currency);
    }
}

// defensive copies for mutable inputs
public final class Schedule {
    private final List<LocalDate> dates;
    public Schedule(List<LocalDate> dates) { this.dates = List.copyOf(dates); }  // immutable copy
    public List<LocalDate> dates() { return dates; }                            // already unmodifiable
}
```

### 5. Lombok — cutting boilerplate (very common in real codebases)

```java
@Getter @Setter @ToString @EqualsAndHashCode @Builder @AllArgsConstructor @NoArgsConstructor
public class Customer {
    private Long id;
    private String name;
    private String email;
}
// Customer.builder().name("Jo").email("j@x.com").build();
```

Lombok is an annotation processor (see [13-Reflection-Annotations](13-Reflection-Annotations.md))
that generates getters/setters/builders/constructors at compile time — the closest thing to
C# auto-properties + records + `with`. `@Slf4j` injects a logger field. Many teams prefer
**records** for immutable data and Lombok for mutable JPA entities. (It's somewhat
controversial; know it, because you'll see it everywhere.)

### 6. Exception hygiene

```java
// Wrap-and-rethrow, preserving the cause (don't lose the stack trace)
try {
    return repository.load(id);
} catch (SQLException e) {
    throw new DataAccessException("loading " + id, e);   // pass the cause!
}

// Never swallow InterruptedException silently
try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();   // restore the flag
    throw new RuntimeException(e);
}
```

Guidelines: prefer **unchecked** exceptions for programming errors and unrecoverable cases;
reserve **checked** for recoverable conditions the caller should handle. Catch the most
specific type. Don't catch `Exception`/`Throwable` broadly. Always include the cause when
re-throwing. (See [02-Fundamentals](02-Fundamentals.md) for the checked/unchecked split.)

### 7. Logging — SLF4J with parameterized messages

```java
private static final Logger log = LoggerFactory.getLogger(OrderService.class);

log.info("Placed order {} for {} items", orderId, count);   // no string concat; lazy formatting
log.error("Failed to process {}", orderId, exception);      // last arg = throwable
```

Use **SLF4J** (the facade) + Logback/Log4j2 (the impl) ≈ `ILogger` + a provider. The `{}`
placeholders avoid building the string when the level is disabled — don't use `+`
concatenation in log calls.

---

## 🪤 Traps for C# developers

- **Writing `getName()` as a "property"** but `PascalCase`ing it (`GetName`) — keep methods `camelCase`.
- **Prefixing interfaces with `I`** — `IUserService` looks foreign; use `UserService` (+ `UserServiceImpl` if needed).
- **`Optional` in fields/parameters/entities** — it's for return types; misusing it bloats code and breaks serialization.
- **Returning `null` for collections** — return `List.of()` / `Collections.emptyList()` instead.
- **Swallowing `InterruptedException`** — always restore the interrupt flag or propagate.
- **Catching `Exception` broadly / empty catch blocks** — hides bugs; catch specific types.
- **String concatenation in logging** — use `{}` placeholders for lazy, structured logging.
- **Mutable `public` fields** — Java has no `init`-only/`required` like C#; use `final` + constructor/record.
- **Overusing Lombok on everything** — prefer records for immutable data; reserve Lombok for entities/mutable beans.

---

## 🎯 Idiom shift

- Internalize the naming table (`camelCase` methods, `get/set/is`, `ALL_CAPS`, no `I`/`_` prefixes).
- Return **`Optional`** (not `null`) for absent values; return **empty collections** (not `null`).
- Favor **`final` + records + defensive copies**; use **constructor injection**.
- Default exceptions to **unchecked**; preserve causes; never silently swallow interrupts.
- Log via **SLF4J with `{}` placeholders**.
- Read ***Effective Java*** — it's the canonical idiom reference, and most of these rules come straight from it.

→ Continue to the ecosystem: [Spring/README.md](Spring/README.md)
