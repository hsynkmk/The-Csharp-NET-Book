# 11 — Advanced Language Features

> Maps to C# [10-AdvancedLanguage](../10-AdvancedLanguage/README.md). Modern Java has caught up on records, sealed types, pattern matching, and text blocks — but **no operator overloading and no `unsafe`**.

---

## ⚡ TL;DR

1. **Records, sealed types, and pattern-matching `switch` all exist** (Java 16/17/21) and are close cousins of their C# counterparts — but the syntax and rules differ.
2. **Sealed is a *hierarchy* restriction** (`sealed ... permits`), like C# 15's `closed` classes — not the C# meaning of `sealed` ("can't inherit", which is `final` in Java).
3. **Pattern matching is strong:** `instanceof` patterns, switch patterns, **record deconstruction patterns**, and guards (`when`). Exhaustive switches over sealed types need no `default`.
4. **Text blocks** (`"""..."""`) ≈ C# raw string literals — but **no string interpolation** anywhere.
5. **No operator overloading, no user-defined implicit/explicit conversions, no `unsafe`/pointers, no extension methods.**

---

## C# → Java mapping

| C# | Java |
|---|---|
| `record Foo(int X)` | `record Foo(int x) {}` |
| `record struct` | *(none)* — no value types |
| `with` expression | *(none)* — write a copy method / builder |
| `sealed class` (no inherit) | `final class` |
| C# 15 `closed class` (subtypes only in the same assembly) | `sealed interface/class ... permits A, B` (subtypes listed explicitly) |
| C# 15 `union U(A, B)` (combine existing types) | *(none)* — model with a `sealed interface` that `A` and `B` implement, which requires owning `A` and `B` |
| `is T t` (type pattern) | `instanceof T t` |
| `switch` expr with patterns | `switch` with `case T t ->` (Java 21) |
| property/positional patterns | **record deconstruction patterns** `case Point(int x, int y)` |
| `when` clause | `when` clause (Java 21) |
| raw string `"""..."""` | text block `"""..."""` |
| `$"{x}"` interpolation | *(none)* — `String.format` / `"%s".formatted(x)` |
| operator overloading | *(none)* |
| `implicit`/`explicit operator` | *(none)* |
| extension methods | *(none)* — static helpers / `static import` |
| `unsafe` / pointers | *(none)* — FFM API |
| `[Flags]` enum bitwise | `EnumSet` |
| `partial` | *(none)* |

---

## ✅ Same as C#

- `var` for local type inference (Java 10+), locals only — see [00-CheatSheet](00-CheatSheet.md).
- Generics, lambdas, and switch *expressions* (arrow form) feel familiar.
- Enhanced `switch` returns a value and has no fall-through with `->`.
- Records give you value semantics, immutability, and concise data carriers.

---

## 🔀 Key differences

### 1. Records — similar, but no `with` and a different "extra members" style

```csharp
// C#
public record Person(string Name, int Age) {
    public bool IsAdult => Age >= 18;
}
var older = person with { Age = person.Age + 1 };   // non-destructive mutation
```

```java
// Java
public record Person(String name, int age) {
    // compact canonical constructor for validation
    public Person {
        if (age < 0) throw new IllegalArgumentException("age");
    }
    public boolean isAdult() { return age >= 18; }   // extra methods OK
}
// NO 'with' expression — write your own copy method:
Person older = new Person(person.name(), person.age() + 1);
```

Accessors are `name()`/`age()` (no `get` prefix, no PascalCase). Records are implicitly
`final`, can implement interfaces, but **cannot extend** a class. `equals`/`hashCode`/
`toString` are generated (see [08-Collections](08-Collections.md)).

### 2. Sealed types — restricted hierarchies

```java
// Java 17+ — closed set of subtypes, enables exhaustive switch
sealed interface Shape permits Circle, Rectangle, Triangle {}

record Circle(double radius) implements Shape {}
record Rectangle(double w, double h) implements Shape {}
record Triangle(double base, double height) implements Shape {}
```

Permitted subtypes must be `final`, `sealed`, or `non-sealed`, and live in the same module/
package. This is the C# 9+ "discriminated-union-ish" pattern, made first-class.

### 3. Pattern matching switch + record deconstruction (the payoff of sealed)

```java
// Java 21 — switch over a sealed type, exhaustive (no default needed), with deconstruction & guards
double area(Shape s) {
    return switch (s) {
        case Circle(double r)            -> Math.PI * r * r;
        case Rectangle(double w, double h) -> w * h;
        case Triangle(double b, double h) when h > 0 -> 0.5 * b * h;
        case Triangle t                  -> 0;        // guard fell through
    };
}
```

```csharp
// C# equivalent
double Area(Shape s) => s switch {
    Circle c            => Math.PI * c.Radius * c.Radius,
    Rectangle r         => r.W * r.H,
    Triangle t when t.H > 0 => 0.5 * t.Base * t.H,
    _                   => 0,
};
```

`instanceof` patterns work in `if` too: `if (obj instanceof String str && !str.isEmpty())`.
`null` must be handled with an explicit `case null ->` (otherwise a `null` selector throws).

### 4. Text blocks — but no interpolation

```java
String json = """
    {
        "name": "%s",
        "age": %d
    }
    """.formatted(name, age);     // no $"" interpolation — use formatted()/String.format
```

Leading whitespace is stripped to the least-indented line (incidental indentation). There is
**no interpolated string** in Java at all — `formatted`, `String.format`, or concatenation.

### 5. Things Java simply doesn't have

```java
// NO operator overloading: BigDecimal needs methods, not '+'
BigDecimal total = a.add(b).multiply(c);    // not a + b * c

// NO implicit/explicit conversion operators — write factory/converter methods
// NO extension methods — use a static utility class
StringUtils.truncate(s, 10);                // not s.Truncate(10)

// NO unsafe/pointers — use the FFM API for native memory (see 15-InteropNative)

// [Flags] enums -> EnumSet (type-safe, no bit fiddling)
EnumSet<Day> weekend = EnumSet.of(Day.SAT, Day.SUN);
weekend.contains(Day.SAT);                  // instead of (flags & Day.Sat) != 0
```

### 6. Java enums are richer than C# enums

C# enums are named integers. Java enums are **full singletons-with-behavior** (this was
covered in [04-TypeSystem](04-TypeSystem.md), but it's a key advanced-language point):

```java
enum Planet {
    EARTH(5.976e24, 6.37814e6), MARS(6.421e23, 3.3972e6);
    private final double mass, radius;
    Planet(double mass, double radius) { this.mass = mass; this.radius = radius; }
    double gravity() { return 6.67e-11 * mass / (radius * radius); }
}
```

---

## 🪤 Traps for C# developers

- **No `with` expressions** on records — write copy constructors/methods or use a builder (Lombok `@With`).
- **No string interpolation** — `String.format`/`"%s".formatted(...)`; `$"..."` doesn't compile.
- **`switch` patterns need `null`/exhaustiveness handling** — non-sealed selectors still need `default`; a `null` selector throws unless you add `case null`.
- **Records can't extend classes** (only implement interfaces) and are always `final`.
- **`sealed` means hierarchy restriction, not "no override"** — use `final` for the latter.
- **No operator overloading** — `BigDecimal`/`BigInteger` math is method calls; `==` on them compares references, not value (use `.equals`/`.compareTo`).
- **No extension methods** — your `s.MyHelper()` becomes `Helper.my(s)`.
- **`var` is locals-only** — not fields, params, or return types.
- **No `partial`** — one class, one file; source generators add separate files, not partials.

---

## 🎯 Idiom shift

- Reach for **`record` + `sealed interface` + pattern `switch`** to model closed data + behavior (Java's take on discriminated unions — the counterpart of C# 15's `closed record class` hierarchies and `union` types).
- Use **`EnumSet`/`EnumMap`** instead of `[Flags]` bit math.
- Use **text blocks** for multi-line literals, and `formatted()` instead of interpolation.
- Accept that helpers are **static methods**, money math is **method calls on `BigDecimal`**, and copies are **explicit**.

→ Next: [12-ModernJava.md](12-ModernJava.md)
