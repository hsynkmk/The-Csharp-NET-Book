# 04 — The Type System

> Maps to C# [03-TypeSystem](../03-TypeSystem/README.md). Value vs reference, structs, enums, tuples, nullability, pattern matching.

---

## ⚡ TL;DR

1. **No value types / structs.** Everything is either a primitive (`int`, `double`, …) or a reference type (a class). Project Valhalla may add value classes later, but not today.
2. **Autoboxing** converts between primitives (`int`) and wrappers (`Integer`) automatically — and the `Integer` cache makes `==` lie. Use `.equals()`.
3. **Java enums are full classes** with fields, constructors, and methods — far richer than C# enums (which are just named integers).
4. **No tuples, no anonymous types.** Use `record`, `Map.Entry`, or arrays.
5. **No nullable-reference-type analysis.** Every reference can be null; the idiom for "maybe absent" return values is `Optional<T>`.

---

## C# → Java mapping

| C# | Java |
|---|---|
| `struct Point { ... }` | *(none)* — use a `class` or `record` |
| `int?` (`Nullable<int>`) | `Integer` (wrapper, already nullable) |
| `(int, string)` tuple | `record Pair(int a, String b)` or `Map.entry(a,b)` |
| `enum Color { Red, Green }` | `enum Color { RED, GREEN }` (but can hold state) |
| anonymous type `new { X = 1 }` | *(none)* — local `record` or `Map` |
| `dynamic` | *(none)* |
| pattern `o is string s` | `o instanceof String s` |
| `default(T)` | `null` (refs) / `0`/`false` (primitives) — no single keyword |
| nullable ref `string?` | *(none, all refs nullable)* — `Optional<String>` for returns |
| `x?.Foo` | `Optional`/explicit null checks |
| `x ?? y` | `Objects.requireNonNullElse(x, y)` / ternary |

---

## ✅ Same as C#

- Reference types live on the heap; variables hold references; assignment copies the reference.
- `null` for "no object"; `NullPointerException` ≈ `NullReferenceException`.
- Upcasting is implicit; downcasting needs a cast and can throw (`ClassCastException` ≈ `InvalidCastException`).
- `instanceof` ≈ `is`; type-pattern variables work the same way.
- Boxing exists (primitive → wrapper) — conceptually like C# boxing of value types.

---

## 🔀 Key differences

### 1. No structs — everything is class or primitive

C# lets you define custom value types (`struct`) that live on the stack/inline and copy by value. **Java has none of this.** The only value-like types are the 8 built-in primitives (`boolean byte short int long float double char`). Every user-defined type is a reference type (heap-allocated, copied by reference).

Consequences:
- A `record` or small class is *not* a value type — it's a heap object with reference semantics. Two distinct `new Point(1,2)` instances are `!=` (unless you override `equals`).
- No `in`/`ref` struct parameters, no `Span<T>`, no stack-allocated aggregates (see [10-MemoryPerformance](10-MemoryPerformance.md)).
- **Project Valhalla** is bringing "value classes" to a future Java, but as of Java 25 it's preview/incubating — don't design around it yet.

### 2. Wrapper types & autoboxing (and the `==` trap)

Each primitive has a wrapper class: `int`↔`Integer`, `double`↔`Double`, `boolean`↔`Boolean`, etc. The compiler auto-converts ("autoboxing"/"unboxing"):

```java
List<Integer> nums = new ArrayList<>();
nums.add(5);            // autobox int -> Integer
int x = nums.get(0);    // auto-unbox Integer -> int
```

Why it matters:
- **Generics can't use primitives.** `List<int>` is illegal; it must be `List<Integer>`. (See [05-Generics](05-Generics.md).) This means hidden boxing in collections — the perf hit C# avoids with `List<int>`.
- **`==` on wrappers compares references.** And Java caches small `Integer` values (-128..127):

```java
Integer a = 127, b = 127;
System.out.println(a == b);       // true  — same cached object
Integer c = 128, d = 128;
System.out.println(c == d);       // false — different objects!
System.out.println(c.equals(d));  // true  — always use .equals
```

- **Unboxing `null` throws** `NullPointerException`: `Integer n = null; int x = n;` blows up.

### 3. Enums are real classes

Java enums are objects, not integer aliases:

```java
public enum Planet {
    MERCURY(3.30e23, 2.44e6),
    EARTH  (5.97e24, 6.37e6);

    private final double mass, radius;
    Planet(double mass, double radius) {       // enum constructor
        this.mass = mass; this.radius = radius;
    }
    public double gravity() {
        return 6.67e-11 * mass / (radius * radius);
    }
}

double g = Planet.EARTH.gravity();
for (Planet p : Planet.values()) { ... }       // values() built in
Planet p = Planet.valueOf("EARTH");            // parse by name
int idx = Planet.EARTH.ordinal();              // position (≈ C# (int) cast)
```

Differences from C#:
- Enum constants can carry **fields, constructors, and methods** — even per-constant behavior (constant-specific method bodies). This is how Java often implements the Strategy pattern.
- There's **no implicit int conversion**; `ordinal()` gives the position but you're discouraged from relying on it.
- You can't assign arbitrary numeric values like `enum E { A = 5 }`; if you need values, add a field.
- Enums work in `switch` and pattern matching, can implement interfaces, and `EnumMap`/`EnumSet` are efficient specialized collections.
- **No `[Flags]`** — for bit flags use `EnumSet<E>` instead of OR-ing values.

### 4. No tuples or anonymous types

```csharp
// C#
var p = (Name: "Alice", Age: 30);
var anon = new { X = 1, Y = 2 };
```

```java
// Java — declare a record (can be local, Java 16+)
record NameAge(String name, int age) {}
var p = new NameAge("Alice", 30);

// Or for a quick pair:
var entry = Map.entry("Alice", 30);   // Map.Entry<String,Integer>
```

Multiple return values: return a `record`, an array, or (rarely) a small holder class. There's no `out` parameter alternative.

### 5. Nullability — no compiler analysis, use `Optional`

Java has **no nullable reference types** (`string?`), no null-state flow analysis, no `?.`/`??`. Every reference may be null and the compiler won't warn you.

The idiomatic tool for *return values that might be absent* is `Optional<T>`:

```java
Optional<User> findUser(long id) { ... }

findUser(1)
    .map(User::name)
    .filter(n -> !n.isEmpty())
    .orElse("anonymous");

User u = findUser(1).orElseThrow(() -> new NotFoundException());
if (findUser(1).isPresent()) { ... }
findUser(1).ifPresent(user -> ...);
```

Guidelines (Effective Java):
- Use `Optional` as a **return type** for "might not exist". 
- **Don't** use it for fields, parameters, or collections (return an empty collection instead).
- It's roughly C#'s nullable-aware return + `??`/`?.` combined into an object, but it's a runtime construct, not a compile-time analysis.

For null defaults without `Optional`:
```java
String name = Objects.requireNonNullElse(input, "default");   // ≈ input ?? "default"
Objects.requireNonNull(arg, "arg must not be null");          // guard clause
```

Tooling fills the gap: `@Nullable`/`@NonNull` annotations (JSpecify, JetBrains, Spring) + IDE/static analysis approximate C#'s NRT, but it's opt-in tooling, not the language.

### 6. Pattern matching

```java
// instanceof pattern (Java 16+)
if (obj instanceof String s && s.length() > 3) {
    System.out.println(s.toUpperCase());
}

// switch patterns + record deconstruction (Java 21+)
String describe(Shape shape) {
    return switch (shape) {
        case Circle(double r)      -> "circle r=" + r;
        case Square(double side)   -> "square s=" + side;
        case null                  -> "none";
        default                    -> "unknown";
    };
}
```

This tracks C#'s pattern matching closely (type patterns, deconstruction, guards via `when`). Java's guard keyword is `when`; deconstruction works on records.

---

## 🪤 Traps for C# developers

- **`==` on `Integer`/`Long`/`String`/any reference compares identity, not value.** Use `.equals()` or `Objects.equals()`.
- **`Integer` cache** makes `==` *sometimes* work (≤127), which is worse than never working — it hides the bug.
- **Unboxing a `null` wrapper → `NullPointerException`**, often in surprising places (e.g. `Map.get` returns `null`, then auto-unboxed).
- **No `List<int>`** — it's `List<Integer>`, and every element is boxed. Perf-sensitive code uses `int[]` or primitive streams.
- **Don't reach for `ordinal()`** as a stored value — reordering enum constants silently breaks persistence.
- **`Optional` is not `Nullable<T>`** — never call `.get()` without checking, and don't put it in fields.

---

## 🎯 Idiom shift

- Model immutable data with **records**; model "absent" returns with **`Optional`**.
- Replace `[Flags]` enums with **`EnumSet`**.
- Use enums for richer behavior than you would in C# — they're a primary modeling tool in Java.
- Compare everything with `.equals()`/`Objects.equals()`; treat `==` as "same object".

→ Next: [05-Generics.md](05-Generics.md)
