# 03a — Generics (constraints, variance, generic math)

## ⚡ 30-second answer

Generics give **type-safe, reusable code without boxing**. Unlike Java, C# generics are **reified** — `List<int>` and `List<string>` are distinct runtime types and the type argument survives to runtime. The JIT emits a **specialized native body per value-type `T`** (so `List<int>` stores ints inline, box-free) and **one shared body for all reference-type `T`** (references are uniform pointers). **Constraints** (`where T : ...`) tell the compiler what `T` can do; **variance** (`out`/`in`) lets generic *interfaces and delegates* flow between related types.

---

## Core mechanics

**Constraints** — what you're allowed to do with `T`:
```csharp
T Max<T>(T a, T b) where T : IComparable<T> => a.CompareTo(b) >= 0 ? a : b;
```

| Constraint | Means |
|---|---|
| `where T : class` | reference type (nullable-aware: `class?` allows null) |
| `where T : struct` | non-nullable value type |
| `where T : notnull` | value type or non-nullable reference type (used for `Dictionary` keys) |
| `where T : new()` | has a public parameterless constructor — **must be last** |
| `where T : SomeBase` / `IFoo` | inherits / implements |
| `where T : unmanaged` | value type containing no managed references → enables `stackalloc`, pointers, interop |
| `where T : U` | one type parameter constrains another |

Order is enforced: `class`/`struct` → base class → interfaces → `new()`. `where T : new(), IDisposable` is a compile error; `where T : IDisposable, new()` is correct.

**Type inference** works from *arguments only* — a `T` that appears solely in the return type can't be inferred:
```csharp
T Process<T>() => default!;
var x = Process();      // ERROR: cannot infer
var y = Process<int>(); // OK
```

**Variance** — interfaces and delegates only, reference types only:
```csharp
IEnumerable<string> s = ...;
IEnumerable<object> o = s;      // covariance:  out T, T only comes OUT
Action<object> ao = x => { };
Action<string> a = ao;          // contravariance: in T, T only goes IN
```

**`default(T)`** compiles to a single `initobj` — zeroed storage. Reference `T` → `null`; value `T` → all-zero instance; `Nullable<T>` → `null`.

**Static abstract members + generic math** (C# 11) — interfaces can require static members, so a type parameter can be *called*:
```csharp
static T Sum<T>(IEnumerable<T> xs) where T : INumber<T> {
    T total = T.Zero;                 // static member through T
    foreach (var x in xs) total += x; // operator through T
    return total;
}
```
This uses the **curiously recurring pattern** `where T : IFoo<T>` — `T` constrains itself so static members can return `T`.

---

## Comparison tables

| Variance | Keyword | Position | Example |
|---|---|---|---|
| Covariant | `out` | output only | `IEnumerable<out T>`, `Func<out TResult>` |
| Contravariant | `in` | input only | `Action<in T>`, `IComparer<in T>` |
| Invariant | (none) | both | `List<T>`, `IList<T>` |

| | C# generics | Java generics |
|---|---|---|
| Runtime info | **reified** — `List<int>` is a real type | **erased** — becomes `List<Object>` |
| Value types | specialized, **no boxing** | boxed (`List<Integer>`) |
| `typeof(T)` / `new T()` | works (with `new()`) | not possible |

---

## 🪤 Traps & gotchas

- **`List<T>` is invariant** — `List<string>` is *not* a `List<object>`. It uses `T` as both input (`Add`) and output (indexer), so variance would be unsafe. Classes can never be variant, only interfaces/delegates.
- **Variance doesn't apply to value types** — `IEnumerable<int>` is **not** an `IEnumerable<object>`; that would require boxing every element, which is a conversion, not a reference reinterpretation.
- **Non-generic `IComparable`/`IEquatable` constraints box** value types on every call (`CompareTo(object)`). Always prefer `IComparable<T>` / `IEquatable<T>`.
- **`default(int?)` is `null`, `default(int)` is `0`** — different types entirely. So `(int?)0 == default(int?)` is **false**.
- **Constraint order** — `new()` must come last, or it won't compile.
- **`where T : class` does not mean "can be null"** under NRT — use `T?` deliberately; unconstrained `T?` means something subtly different for value vs reference types.
- **Static fields on a generic type are per-instantiation** — `Cache<int>.Count` and `Cache<string>.Count` are *different* fields. Occasionally useful, often a surprise.

---

## ❓ Likely questions

**Q: Why generics over `object`?**
A: Compile-time type safety, no boxing for value types, and JIT specialization for performance.

**Q: Are C# generics erased like Java's?**
A: No — they're **reified**. Type arguments survive at runtime, so `typeof(T)`, `new T()`, and value-type specialization all work.

**Q: How many native bodies does the JIT emit for `List<int>`, `List<string>`, `List<User>`?**
A: Two — one specialized for `int`, one shared by all reference types.

**Q: Covariance vs contravariance?**
A: Covariant (`out`) lets a more-derived `T` be used where a base is expected (output positions). Contravariant (`in`) lets a more-base `T` be used (input positions). Reference types only.

**Q: Why is `List<T>` invariant?**
A: `T` appears in both input and output positions, so allowing `List<string>` as `List<object>` would let you `Add` a non-string.

**Q: What does `where T : unmanaged` unlock?**
A: `T` has no managed references anywhere in its fields, so you can `stackalloc T[n]`, take pointers, and use it in interop.

**Q: What are static abstract members for?**
A: Calling static members and operators *through* a type parameter — the foundation of generic math (`INumber<T>`, `T.Zero`, `T + T`).

**Q: What does `default(T)` do for an unconstrained `T`?**
A: Zeroes the storage: `null` for reference types, all-zero instance for structs, `null` for `Nullable<T>`.

---

## 🎓 Senior Extra

- **Why the sharing rule exists**: reference-type `T` is always a pointer of the same size and layout, so one code body suffices, dispatching through a hidden generic-context token. Value types differ in size and layout, so each needs its own **monomorphized** body — box-free but more JIT'd code (a real cost for AOT binary size).
- **`EqualityComparer<T>.Default` avoids boxing** for value types implementing `IEquatable<T>`: it selects `GenericEqualityComparer<T>`, which calls `a.Equals(b)` via the IL `constrained.` prefix — a direct call with no box. Without `IEquatable<T>` it falls back to `object.Equals` and boxes. This is why implementing `IEquatable<T>` on a struct matters so much ([06-Equality.md](06-Equality.md)).
- **The `constrained.` IL prefix** lets a call on a `T` be resolved at JIT time: for value types it becomes a direct call (no box) if the type overrides the method, and a box only if it doesn't.
- **Open vs closed generic types**: `typeof(List<>)` is the **open** type (used with `MakeGenericType` in reflection); `typeof(List<int>)` is **constructed/closed** ([26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md)).
- **`new T()` used to be slow** (it went through `Activator.CreateInstance`); since .NET 6 it's a JIT intrinsic and effectively free.
- **Generic virtual methods defeat sharing** and can force expensive runtime lookups — avoid them in hot paths.
- **`where T : struct, Enum`** enables allocation-free generic enum helpers; `Enum.HasFlag` historically boxed, which is why hand-rolled bit tests were common.

→ Deeper: [`../04-Generics/`](../04-Generics/README.md) · Related: [03b-Delegates-Events.md](03b-Delegates-Events.md), [01-TypeSystem.md](01-TypeSystem.md)
