# 05 — Generics

> Maps to C# [04-Generics](../04-Generics/README.md). The single biggest "wait, what?" for a C# developer.

---

## ⚡ TL;DR

1. **Type erasure.** Generic type info is erased at compile time — at runtime `List<String>` and `List<Integer>` are the *same* class `List`. C# reifies generics; Java does not.
2. Because of erasure you **cannot** do `new T()`, `new T[]`, `o instanceof List<String>`, or `T.class`.
3. **No `List<int>`** — primitives must be boxed (`List<Integer>`). C#'s zero-cost `List<int>` doesn't exist.
4. **Variance is per-use via wildcards** (`? extends T`, `? super T`), not declared on the type (`out`/`in`). Mnemonic: **PECS**.
5. No generic constraints like `where T : new()` / `struct` / `class`; only **bounds** (`<T extends Comparable<T>>`).

---

## C# → Java mapping

| C# | Java |
|---|---|
| `class Box<T>` | `class Box<T>` |
| `where T : Base` | `<T extends Base>` |
| `where T : IFoo` | `<T extends Foo>` (also `extends`!) |
| `where T : Base, IFoo` | `<T extends Base & Foo>` |
| `where T : new()` | *(none)* — pass a `Supplier<T>` |
| `where T : struct` / `class` | *(none)* |
| `out T` (covariant) | `<? extends T>` (use-site) |
| `in T` (contravariant) | `<? super T>` (use-site) |
| `default(T)` | `null` (always, erased) |
| `typeof(T)` / `T` reified | pass `Class<T>` explicitly |
| `List<int>` | `List<Integer>` (boxed) |
| `Dictionary<K,V>` | `Map<K,V>` |

---

## ✅ Same as C#

- Generic classes, interfaces, and methods; multiple type parameters.
- Bounded type parameters (constraints) for calling methods on `T`.
- Generic methods with inference: `<T> T first(List<T> xs)`.
- The *source-level* experience feels similar for everyday collection use.

---

## 🔀 Key differences

### 1. Type erasure — the core concept

In C#, `List<int>` and `List<string>` are **distinct types at runtime**; the JIT generates specialized code and you can ask `typeof(T)`. This is *reification*.

In Java, generics are a **compile-time-only** feature. The compiler checks types, then **erases** them, replacing type parameters with their bound (usually `Object`) and inserting casts. At runtime there is just one raw `List`.

```java
List<String> a = new ArrayList<>();
List<Integer> b = new ArrayList<>();
System.out.println(a.getClass() == b.getClass());  // true! both are class ArrayList
```

What erasure forbids:

```java
class Box<T> {
    T value;
    T make() {
        return new T();          // ❌ compile error — T is erased, no runtime type
    }
    T[] array() {
        return new T[10];        // ❌ can't create generic arrays
    }
    boolean check(Object o) {
        return o instanceof List<String>;  // ❌ can't test erased type args
    }
    Class<T> type() {
        return T.class;          // ❌ no such thing
    }
}
```

Workarounds (you'll see all of these in real code):

```java
// new T() -> pass a factory
class Box<T> {
    private final Supplier<T> factory;
    Box(Supplier<T> factory) { this.factory = factory; }
    T make() { return factory.get(); }
}

// T.class -> pass the Class token (the "type token" pattern)
<T> T parse(String json, Class<T> type) { ... }   // exactly what Jackson/Gson do
parse(s, User.class);

// generic array -> use a List, or create Object[] and cast (with @SuppressWarnings)
```

### 2. No `List<int>` — boxing is mandatory

Type parameters must be reference types (because they erase to `Object`). So:

```java
List<Integer> nums = new ArrayList<>();   // boxed Integer, not int
Map<String, Long> counts = new HashMap<>();
```

Every element is a heap-allocated wrapper. C#'s `List<int>` stores raw ints contiguously with no boxing — Java cannot. For performance-critical numeric code, drop to `int[]`, `long[]`, or **primitive streams** (`IntStream`, `LongStream`, `DoubleStream`) which avoid boxing. (See [07-Streams](07-Streams.md).)

### 3. Variance: wildcards (use-site) vs `in`/`out` (declaration-site)

C# declares variance on the interface: `IEnumerable<out T>` is covariant for all uses. Java declares variance **at the point of use** with wildcards.

```java
// Covariance — "producer": read T or subtypes out of it
double sumOf(List<? extends Number> nums) {   // accepts List<Integer>, List<Double>, ...
    double s = 0;
    for (Number n : nums) s += n.doubleValue();
    return s;                                  // can READ, but can't ADD (except null)
}

// Contravariance — "consumer": write T or supertypes into it
void fillWithZeros(List<? super Integer> sink) {  // accepts List<Integer>, List<Number>, List<Object>
    sink.add(0);                                   // can WRITE, but reads come out as Object
}
```

```csharp
// C# — variance baked into the type once
IEnumerable<Animal> animals = new List<Dog>();   // covariant because IEnumerable<out T>
```

**PECS — Producer Extends, Consumer Super:**
- If a parameter *produces* `T` for you to read → `? extends T`.
- If a parameter *consumes* `T` you give it → `? super T`.

Unbounded wildcard `List<?>` means "list of unknown type" — you can read elements as `Object` and only `add(null)`. Useful for code that doesn't care about the element type.

### 4. Bounds instead of constraints

```java
// Single bound (class or interface — both use 'extends')
<T extends Comparable<T>> T max(List<T> xs) { ... }

// Multiple bounds: one class (first) + interfaces, joined with &
<T extends Number & Comparable<T>> T pick(T a, T b) { ... }
```

There's no equivalent of `where T : new()` (use a `Supplier`/factory), `where T : struct`/`class` (no value types), or `where T : unmanaged`. There's also **no generic math** — Java has no `INumber<T>`-style static-abstract-member interface, so you can't write generic arithmetic over numeric types the way C# 11 allows.

### 5. Raw types & unchecked warnings (legacy hazard)

Because generics were retrofitted in Java 5 (with erasure, for backward compat), you can still use **raw types**:

```java
List list = new ArrayList();   // raw — no type parameter, legal but unsafe
list.add("a");
list.add(1);                   // compiles! type safety lost
```

This generates "unchecked" warnings. Don't write raw types; you'll only meet them in old code. `@SuppressWarnings("unchecked")` is the (sometimes necessary) escape hatch.

---

## 🪤 Traps for C# developers

- **`new T()` / `new T[]` / `T.class` don't exist** — pass a `Supplier<T>` or `Class<T>`. This is the most common porting wall.
- **You can't overload on generic type args** — `void f(List<String>)` and `void f(List<Integer>)` clash (same erasure).
- **`instanceof` can't check type arguments** — `x instanceof List<String>` is illegal; only `x instanceof List<?>`.
- **`List<Dog>` is NOT a `List<Animal>`** (generics are invariant) — you need `List<? extends Animal>`. (Arrays *are* covariant, which is the opposite and a separate trap.)
- **Hidden boxing everywhere** in generic collections — watch perf-sensitive paths.
- **`catch (MyException<T> e)`** is illegal — you can't catch a generic exception type (erasure).

---

## 🎯 Idiom shift

- Reach for the **type-token pattern** (`Class<T>` parameter) whenever you'd have used `typeof(T)` or `new T()`.
- Apply **PECS** to every generic method signature with a collection parameter.
- Use **primitive streams / primitive arrays** to escape boxing in hot loops.
- Remember: generics are a *compile-time tool* in Java. At runtime, the type is gone.

→ Next: [06-Lambdas-FunctionalInterfaces.md](06-Lambdas-FunctionalInterfaces.md)
