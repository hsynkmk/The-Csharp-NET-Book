# 03a — Generics — Coding Questions

> Predict the output / find the bug. Cover the answer, decide, then reveal. (Concepts: [03a-Generics.md](03a-Generics.md))

---

### Q1 — Will this compile?
```csharp
IEnumerable<string> strings = new List<string>();
IEnumerable<object> objects = strings;        // (a)
List<string> ls = new();
List<object> lo = ls;                          // (b)
```
<details><summary>Answer</summary>

**(a) compiles** — `IEnumerable<out T>` is **covariant** (T only comes out). **(b) fails** — `List<T>` is **invariant**: it uses T as input (`Add`) and output (indexer), so allowing it would let you `Add` a non-string. Variance applies to interfaces and delegates only, never to concrete generic classes.
</details>

---

### Q2 — Why box? Fix it.
```csharp
T Max<T>(T a, T b) where T : IComparable    // non-generic IComparable
    => a.CompareTo(b) >= 0 ? a : b;
Max(3, 5);   // any hidden cost?
```
<details><summary>Answer</summary>

`where T : IComparable` (non-generic) declares `CompareTo(object)`, so calling it **boxes** both value types. **Fix:** `where T : IComparable<T>` — the generic interface takes `T` directly, no boxing.
</details>

---

### Q3 — Does this compile?
```csharp
public T Process<T>() => default!;
var x = Process();
```
<details><summary>Answer</summary>

**No** — "the type arguments cannot be inferred from the usage". Inference works from **arguments only**; a `T` appearing solely in the return type gives the compiler nothing to infer from. Fix: `Process<int>()`.
</details>

---

### Q4 — Constraint order
```csharp
public class Box<T> where T : new(), IDisposable { }
```
<details><summary>Answer</summary>

**Compile error.** Constraints have a required order: `class`/`struct` first, then base class, then interfaces, and **`new()` last**. Correct: `where T : IDisposable, new()`.
</details>

---

### Q5 — What's the output?
```csharp
int? a = 0;
int? b = default;
Console.WriteLine(a == b);
```
<details><summary>Answer</summary>

**`False`**. `a` holds the value `0`; `b` is `default(int?)` which is **`null`** (`HasValue == false`). `default(int?)` and `default(int)` are entirely different — a classic mix-up.
</details>

---

### Q6 — Generic specialization (senior)
```csharp
// How many native method bodies does the JIT generate for the body of List<T>.Add?
List<int>    a = new();
List<long>   b = new();
List<string> c = new();
List<object> d = new();
```
<details><summary>Answer</summary>

**Three.** One specialized body each for `int` and `long` (value types are monomorphized — different sizes/layouts), and **one shared** body covering `string` **and** `object` (all reference-type `T` share code because references are uniform pointers). This is why value-type generics are box-free but grow code size.
</details>

---

### Q7 — Static field on a generic type
```csharp
class Counter<T> { public static int Count; }
Counter<int>.Count++;
Counter<string>.Count++;
Counter<int>.Count++;
Console.WriteLine($"{Counter<int>.Count} {Counter<string>.Count}");
```
<details><summary>Answer</summary>

**`2 1`**. Each *constructed* generic type gets its **own** set of static fields — `Counter<int>` and `Counter<string>` are different runtime types. Occasionally a useful per-type cache; often a surprise.
</details>

---

### Q8 — Covariance with a value type
```csharp
IEnumerable<int> ints = new List<int> { 1, 2 };
IEnumerable<object> objs = ints;   // ?
```
<details><summary>Answer</summary>

**Compile error.** Variance requires a **reference conversion** — reinterpreting the same pointer. `int` → `object` is a **boxing** conversion (it changes the representation), so covariance does not apply. `IEnumerable<string>` → `IEnumerable<object>` is fine.
</details>

---

### Q9 — Why does implementing `IEquatable<T>` matter here?
```csharp
struct Point : IEquatable<Point> { public int X, Y; /* Equals(Point) implemented */ }
var set = new HashSet<Point>();
for (int i = 0; i < 1_000_000; i++) set.Add(new Point { X = i });
```
<details><summary>Answer</summary>

`EqualityComparer<Point>.Default` picks `GenericEqualityComparer<Point>` because `Point` implements `IEquatable<Point>`; it calls `Equals(Point)` directly via the IL `constrained.` prefix — **no boxing**. Without `IEquatable<T>` it falls back to `ObjectEqualityComparer<T>`, which calls `object.Equals(object)` and **boxes twice per comparison** (plus the slow reflection-based `ValueType.Equals`). Same code, wildly different allocation profile.
</details>

---

### Q10 — Reified vs erased
```csharp
// What do these print in C#, and what would the Java equivalent do?
Console.WriteLine(typeof(List<int>) == typeof(List<string>));
Console.WriteLine(new List<int>().GetType().GetGenericArguments()[0].Name);
```
<details><summary>Answer</summary>

**`False`** then **`Int32`**. C# generics are **reified** — the type argument survives to runtime, so `List<int>` and `List<string>` are distinct types and you can recover `T`. Java erases generics (both would be `List`), which is why Java has no `new T()`, no `typeof(T)`, and boxes every `List<Integer>` element.
</details>
