# 08a — Advanced Language — Coding Questions

> Predict the output / find the bug. Cover the answer, decide, then reveal. (Concepts: [08a-AdvancedLanguage.md](08a-AdvancedLanguage.md))

---

### Q1 — record value equality
```csharp
record Person(string Name, int Age);
var a = new Person("Ann", 30);
var b = new Person("Ann", 30);
Console.WriteLine(a == b);
Console.WriteLine(ReferenceEquals(a, b));
```
<details><summary>Answer</summary>

**`True`** then **`False`**. Records generate value-based `Equals`/`==` (same `Name` + `Age` → equal), but they are still distinct heap objects with different references.
</details>

---

### Q2 — Records are shallow-immutable
```csharp
record Order(List<string> Items);
var a = new Order(new List<string> { "x" });
var b = a with { };
b.Items.Add("y");
Console.WriteLine(a.Items.Count);
```
<details><summary>Answer</summary>

**`2`**. `with` performs a **shallow** copy — `a` and `b` share the *same* `List` instance. Records protect their own properties from reassignment, not the contents of mutable members. Use `ImmutableList<T>` for real immutability.
</details>

---

### Q3 — Record inheritance and equality
```csharp
record Base(int X);
record Derived(int X) : Base(X);
Base a = new Base(1);
Base b = new Derived(1);
Console.WriteLine(a == b);
```
<details><summary>Answer</summary>

**`False`**. The generated `Equals` compares the synthesized **`EqualityContract`** (the runtime type) before comparing fields. A `Derived` is never equal to a `Base` even with identical values — which is exactly the behaviour that makes record inheritance equality-safe. ([06-Equality.md](06-Equality.md))
</details>

---

### Q4 — Switch expression non-exhaustive
```csharp
string Classify(int n) => n switch {
    > 0 => "positive",
    < 0 => "negative"
};
Console.WriteLine(Classify(0));
```
<details><summary>Answer</summary>

**Throws `SwitchExpressionException`** at runtime — `0` matches neither arm. The compiler only *warns* about non-exhaustiveness; it does not stop you. Add `0 => "zero"` or a `_` arm.
</details>

---

### Q5 — NRT is compile-time only
```csharp
#nullable enable
string name = GetName();   // declared non-nullable
Console.WriteLine(name.Length);
static string GetName() => null!;   // lies to the compiler
```
<details><summary>Answer</summary>

**Throws `NullReferenceException`** at runtime. NRT is **compile-time analysis only** — `null!` suppresses the warning but `null` still flows. Annotations are warnings, not guarantees; keep guard clauses for anything crossing a trust boundary (deserialization, reflection, un-annotated libraries).
</details>

---

### Q6 — List pattern
```csharp
int[] a = { 1, 2, 3, 4 };
var r = a switch {
    [var first, .., var last] => $"{first}..{last}",
    []                        => "empty",
    _                         => "other"
};
Console.WriteLine(r);
```
<details><summary>Answer</summary>

**`1..4`**. The list pattern `[var first, .., var last]` binds the first and last elements while `..` (the slice pattern) absorbs the middle. C# 11.
</details>

---

### Q7 — Pattern order matters
```csharp
record Person(string Name, int Age);
string Describe(Person p) => p switch {
    { Age: > 0 }   => "minor",
    { Age: >= 18 } => "adult",
    _              => "unknown"
};
Console.WriteLine(Describe(new Person("X", 30)));
```
<details><summary>Answer</summary>

**`minor`** — and that is the bug. Patterns are tested **top to bottom**, and `Age: > 0` already matches 30, so the `>= 18` arm is unreachable for every positive age. Order patterns most-specific first. (The compiler warns only when an arm is *provably* fully subsumed, which this one is not.)
</details>

---

### Q8 — required members
```csharp
class Config { public required string Url { get; init; } public int Timeout { get; init; } }
var c = new Config { Timeout = 30 };   // ?
```
<details><summary>Answer</summary>

**Compile error** — `Url` is `required` but not set in the initializer. `required` (C# 11) enforces "must be assigned at initialization" without needing a constructor, so it composes with object initializers and `init`-only immutability.
</details>

---

### Q9 — Target-typed new + collection expression
```csharp
List<int> a = new() { 1, 2 };
int[] b = [3, 4];
List<int> c = [..a, ..b, 5];
Console.WriteLine(string.Join(",", c));
```
<details><summary>Answer</summary>

**`1,2,3,4,5`**. `[..a, ..b, 5]` is a **collection expression** using the **spread** element `..` — it flattens `a` and `b` in place, then appends `5`. C# 12.
</details>

---

### Q10 — Primary constructor capture (senior)
```csharp
class Counter(int start) {
    private int _value = start;
    public int Next() => ++_value;
    public int Start => start;      // what does this do to the object?
}
```
<details><summary>Answer</summary>

It **compiles and works**, but note the difference: `_value = start` uses `start` only during construction, whereas the `Start` property *captures* it — forcing the compiler to emit a **hidden private field** holding `start` for the object's lifetime. With a large captured argument this quietly keeps it alive. Also, primary-constructor parameters are **mutable** (`start++` inside a method is legal), which surprises people expecting `readonly`.
</details>
