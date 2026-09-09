# 02 — Fundamentals

> Maps to C# [01-Fundamentals](../01-Fundamentals/README.md). Variables, primitives, strings, operators, control flow, exceptions.

---

## ⚡ TL;DR

1. **Checked exceptions** are Java's single biggest "what is this?" — the compiler forces you to declare or catch certain exceptions. C# has nothing like it.
2. **No `decimal`.** Use `BigDecimal` for money. And no unsigned integer types (except `char`).
3. **Integer overflow wraps silently always** — no `checked`/`unchecked`. Use `Math.addExact` to detect overflow.
4. `var` exists (Java 10+) but **locals only**. No `const` — use `static final`.
5. `switch` got expression form (Java 14+) and pattern matching (Java 21+); strings work in `switch`.

---

## C# → Java mapping

| C# | Java | Notes |
|---|---|---|
| `var x = 5;` | `var x = 5;` | locals only |
| `const int N = 3;` | `static final int N = 3;` | (as a field) |
| `int.Parse(s)` | `Integer.parseInt(s)` | |
| `int.TryParse(s, out var n)` | *(none)* | `try/catch NumberFormatException` |
| `$"{a}+{b}={a+b}"` | `"%d+%d=%d".formatted(a,b,a+b)` | **no string interpolation** |
| `string.IsNullOrEmpty(s)` | `s == null || s.isEmpty()` | (or `StringUtils` from Apache/Spring) |
| `s.Length` | `s.length()` | method, not property |
| `arr.Length` | `arr.length` | field, no parens (arrays only) |
| `list.Count` | `list.size()` | method |
| `Console.WriteLine(x)` | `System.out.println(x)` | |
| `throw new X()` | `throw new X();` | but X may be *checked* |

---

## ✅ Same as C#

- `int`, `long`, `double`, `float`, `boolean`, `char` behave as you expect.
- Operators (`+ - * / % == != < > && || ! & | ^ << >>`), ternary `?:`, compound assignment.
- `if/else`, `while`, `do/while`, classic `for`, `break`, `continue`.
- Integer division truncates; `5 / 2 == 2`; `5.0 / 2 == 2.5`. `%` is remainder.
- Strings are immutable reference types; `+` concatenates; use `StringBuilder` in loops.
- `==` on numbers compares values.

---

## 🔀 Key differences

### 1. Checked exceptions (the big one)

Java splits exceptions into two kinds:

- **Unchecked** (`RuntimeException` and subclasses, plus `Error`) — like all C# exceptions. Not declared, not enforced.
- **Checked** (everything else extending `Exception`) — the compiler **forces** you to either `catch` them or declare `throws` on your method.

```java
// Java — IOException is checked, so this won't compile without handling it
String read(Path p) throws IOException {   // must declare it...
    return Files.readString(p);
}

// ...or catch it
String readSafe(Path p) {
    try {
        return Files.readString(p);
    } catch (IOException e) {
        throw new UncheckedIOException(e);   // common: wrap into an unchecked one
    }
}
```

```csharp
// C# — no such concept; IOException just propagates
string Read(string p) => File.ReadAllText(p);
```

**Why C# devs hate it at first:** it's viral — `throws` propagates up call chains and pollutes signatures, and it breaks lambdas (functional interfaces don't declare checked exceptions). **Common survival patterns:**
- Wrap checked into unchecked: `throw new RuntimeException(e);` or a domain exception.
- In modern code, many teams favor unchecked exceptions for business logic and only deal with checked ones at I/O boundaries.
- Lombok's `@SneakyThrows` and helper wrappers exist to dodge it in lambdas.

### 2. No `decimal` — use `BigDecimal`

There is no 128-bit decimal primitive. For money/exact decimals:

```java
// Java
BigDecimal price = new BigDecimal("19.99");      // ⚠ use the String ctor, not double!
BigDecimal total = price.multiply(BigDecimal.valueOf(3));
total = total.setScale(2, RoundingMode.HALF_UP);
```

```csharp
// C#
decimal price = 19.99m;
decimal total = price * 3;
```

`BigDecimal` is immutable (operations return new instances), verbose, and you must be careful to construct from `String` (not `double`, which reintroduces binary float error). There is no operator overloading, so it's `.add()`/`.multiply()`, not `+`/`*`.

### 3. No unsigned integers; `byte` is signed

- No `uint`, `ulong`, `ushort`, `sbyte`. `byte` is **signed** (-128..127).
- `char` is the only unsigned 16-bit type.
- For unsigned math, use static helpers: `Integer.toUnsignedLong(x)`, `Long.divideUnsigned(...)`, `Integer.parseUnsignedInt(...)`.

### 4. Overflow always wraps — no `checked`

```java
int x = Integer.MAX_VALUE;
x = x + 1;                 // silently wraps to Integer.MIN_VALUE, no exception ever
int y = Math.addExact(Integer.MAX_VALUE, 1);  // throws ArithmeticException
```

C#'s `checked { }` block and project-wide overflow checking have no Java equivalent; you opt in per-operation with `Math.*Exact`.

### 5. `var`, `final`, and constants

```java
var count = 0;                    // inferred int (Java 10+), locals only
final int max = 100;             // like 'readonly' local — can't reassign
static final int MAX_RETRIES = 3; // the 'const' equivalent (as a class field), ALL_CAPS by convention
```

- No `const` keyword. `static final` of a primitive/`String` is inlined by the compiler like C#'s `const`.
- `final` on a local/param/field means "assign once" — same as C# `readonly` for fields, and it's what lambdas require for captured variables ("effectively final").

### 6. Strings — methods, not properties; no interpolation

```java
String s = "Hello";
int len = s.length();              // method() — C# uses .Length property
char c = s.charAt(0);              // not s[0]
boolean has = s.contains("ell");
String up = s.toUpperCase();
String[] parts = "a,b,c".split(",");
String joined = String.join("-", parts);
boolean eq = s.equals("Hello");    // ⚠ NEVER use == to compare strings (see traps)
```

**No string interpolation.** Options:
```java
String msg = "Hello, " + name + "!";                 // concatenation
String msg2 = String.format("Hello, %s!", name);     // printf-style
String msg3 = "Hello, %s!".formatted(name);          // Java 15+ instance form
```
(A `STR."...\{name}..."` template feature was previewed and then *withdrawn* — do not rely on it.)

**Text blocks** (Java 15+) replace C# raw/verbatim strings:
```java
String json = """
    { "name": "%s" }
    """.formatted(name);
```

### 7. `switch` — expression + patterns

```java
// Arrow form, expression-valued (Java 14+) — no fall-through, no break needed
String size = switch (count) {
    case 0 -> "empty";
    case 1, 2, 3 -> "small";
    default -> "large";
};

// Strings allowed
switch (cmd) {
    case "start": ...; break;     // classic colon form still exists (with fall-through)
}

// Pattern matching + guards (Java 21+)
String describe(Object o) {
    return switch (o) {
        case Integer i when i > 0 -> "positive int";
        case Integer i           -> "int";
        case String str          -> "string of length " + str.length();
        case null                -> "null";
        default                  -> "other";
    };
}
```

### 8. Arrays

```java
int[] a = {1, 2, 3};
int[] b = new int[5];          // zero-initialized
int len = a.length;            // field, no parens
for (int x : a) { ... }        // enhanced-for == C# foreach
```

⚠ **Java arrays are covariant** and check at runtime: `Object[] o = new String[2]; o[0] = 1;` compiles but throws `ArrayStoreException`. C# arrays have the same (mis)feature, so this should feel familiar.

---

## 🪤 Traps for C# developers

- **`==` on strings/objects compares references, not values.** Use `.equals()`. `"a"+"" == "a"` may be `false`. This is the #1 bug C# devs write in Java.
- **`.length` (array, field) vs `.length()` (String, method) vs `.size()` (collections, method)** — three different spellings.
- **Checked exceptions break your lambdas** — a `Stream.map` lambda can't throw `IOException` without wrapping.
- **`Integer` vs `int` and the cache:** `Integer a = 127, b = 127; a == b` is `true`; at `128` it's `false` (autobox cache). See [04-TypeSystem](04-TypeSystem.md). Always compare wrappers with `.equals()`.
- **No `out`/`ref`** — `Integer.parseInt` throws instead of a `TryParse` pattern. Wrap in try/catch or write a helper.
- **Integer overflow is silent** — no project setting saves you.

---

## 🎯 Idiom shift

- Methods are `camelCase`: `getName()`, `parseInt()`, not `GetName()`.
- Constants are `ALL_CAPS_SNAKE`.
- Compare with `.equals()`; reach for `Objects.equals(a, b)` for null-safe comparison.
- Use `BigDecimal` for any money; never `double`.

→ Next: [03-OOP.md](03-OOP.md)
