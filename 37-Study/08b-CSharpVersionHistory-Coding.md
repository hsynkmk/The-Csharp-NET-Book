# 08b — C# Versions — Coding Questions

> Name the version, predict the output, spot the migration hazard. (Concepts: [08b-CSharpVersionHistory.md](08b-CSharpVersionHistory.md))

---

### Q1 — Which version, and what does it print?
```csharp
var xs = new[] { 1, 2, 3, 4, 5 };
Console.WriteLine(string.Join(",", xs[1..^1]));
Console.WriteLine(xs[^1]);
```
<details><summary>Answer</summary>

**`2,3,4`** then **`5`**. Ranges and indices — **C# 8**. `1..^1` is "from index 1 up to but excluding the last"; `^1` is "one from the end". Note `^0` is the length (a valid *end* marker, but an out-of-range *index*).
</details>

---

### Q2 — The `field` keyword breaking change (C# 14)
```csharp
public class Widget {
    private string field = "outer";     // a real variable named 'field'
    public string Name {
        get => field;                   // C# 13 vs C# 14: what does this bind to?
        set { }
    }
}
```
<details><summary>Answer</summary>

Under **C# 13** `field` binds to the private variable → returns `"outer"`. Under **C# 14** `field` is a contextual keyword inside an accessor and binds to the property's **compiler-generated backing field** → returns `null`. This is the language's real breaking-change risk on upgrade. **Fix:** rename the variable, or write `@field` to force the identifier interpretation.
</details>

---

### Q3 — Why doesn't this integration test compile?
```csharp
// Program.cs uses top-level statements
var app = WebApplication.Create();
app.Run();

// In the test project:
var factory = new WebApplicationFactory<Program>();
```
<details><summary>Answer</summary>

Top-level statements generate an **internal** `Program` class, so the test project cannot see it. **Fix:** add `public partial class Program { }` at the bottom of `Program.cs`, or expose it with `[assembly: InternalsVisibleTo("MyTests")]`. ([28-Testing.md](28-Testing.md))
</details>

---

### Q4 — record struct mutability
```csharp
record struct Point(int X, int Y);
var p = new Point(1, 2);
p.X = 99;                       // does this compile?
Console.WriteLine(p);
```
<details><summary>Answer</summary>

**It compiles** and prints `Point { X = 99, Y = 2 }`. A `record struct` has **mutable** (`get`/`set`) positional properties by default — unlike `record class`, whose positional properties are `init`. Write **`readonly record struct`** to get the immutability most people assume. (C# 10.)
</details>

---

### Q5 — `params` collections (C# 13)
```csharp
static int Sum(params ReadOnlySpan<int> xs) {
    int t = 0; foreach (var x in xs) t += x; return t;
}
Console.WriteLine(Sum(1, 2, 3));
```
<details><summary>Answer</summary>

**`6`**, with **no array allocation**. Before C# 13, `params` meant `params int[]` — every call site allocated an array. `params ReadOnlySpan<T>` lets the compiler stack-allocate the arguments instead. This is the zero-alloc form now used throughout the BCL.
</details>

---

### Q6 — The `Lock` type (C# 13)
```csharp
private readonly object _gate = new();
private readonly System.Threading.Lock _lock = new();

lock (_gate) { }     // (a)
lock (_lock) { }     // (b)
```
<details><summary>Answer</summary>

Both compile, but **(b)** is better: `lock` on a `System.Threading.Lock` uses a dedicated, faster implementation (`EnterScope`) rather than `Monitor` on the object header, and the type signals intent. Watch the trap — if you assign a `Lock` to an `object`-typed variable, `lock` silently falls back to the **old** `Monitor` path with no warning. ([11-Synchronization-and-MemoryModel.md](11-Synchronization-and-MemoryModel.md))
</details>

---

### Q7 — Where did this name come from?
```csharp
// Program.cs — no using directives at all
var list = new List<string>();
Console.WriteLine(list.Count);
```
<details><summary>Answer</summary>

**Implicit usings** (C# 10 / .NET 6): `<ImplicitUsings>enable</ImplicitUsings>` injects a per-SDK set of `global using` directives (`System`, `System.Collections.Generic`, `System.Linq`, …). Combined with **global usings** you can declare yourself, this is why names resolve with no visible `using` — and also why you occasionally get a baffling ambiguity error from a namespace you never imported.
</details>

---

### Q8 — Generic math (C# 11)
```csharp
static T Sum<T>(IEnumerable<T> xs) where T : INumber<T> {
    T total = T.Zero;
    foreach (var x in xs) total += x;
    return total;
}
Console.WriteLine(Sum(new[] { 1, 2, 3 }));
Console.WriteLine(Sum(new[] { 1.5, 2.5 }));
```
<details><summary>Answer</summary>

**`6`** then **`4`**. `INumber<T>` relies on **static abstract interface members** (C# 11) so `T.Zero` and `operator +` can be called *through the type parameter*. Before this, generic arithmetic was impossible without `dynamic` or per-type overloads. ([03a-Generics.md](03a-Generics.md))
</details>

---

### Q9 — Why is this no longer a performance mistake?
```csharp
logger.LogDebug($"Processing {order.Id} with {order.Items.Count} items");
// Debug logging is disabled in production.
```
<details><summary>Answer</summary>

Because of **interpolated string handlers** (C# 10). The logging overload takes a handler type, and the handler is told the log level up front — when `Debug` is disabled it **never appends anything and never builds the string**, so the interpolation and boxing cost disappear. With plain `string` parameters this line would format eagerly on every call, which is why the old advice was `if (logger.IsEnabled(...))`.
</details>

---

### Q10 — Escape analysis (.NET 10, senior)
```csharp
static int Compute() {
    var p = new Point(1, 2);   // class Point
    return p.X + p.Y;          // p never leaves this method
}
```
<details><summary>Answer</summary>

In **.NET 10** the JIT's **escape analysis** can prove `p` never escapes `Compute` and **stack-allocate it** (or scalar-replace it into registers entirely), eliminating the heap allocation and GC pressure — with **no source change**. Two interview-relevant consequences: "it's a class so it's on the heap" is no longer strictly true, and allocation microbenchmarks must be re-measured per runtime version. ([14-Runtime-CLR-JIT.md](14-Runtime-CLR-JIT.md))
</details>
