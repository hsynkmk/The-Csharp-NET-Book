# C# 14 (.NET 10, November 2025)

> Ships with **.NET 10, the current LTS**. Features: extension members, the `field` keyword, null-conditional assignment `?.=`, implicit span conversions, unbound generics in `nameof`, modifiers on simple lambda parameters, partial constructors and events, user-defined compound assignment, and the preprocessor directives for file-based apps. The newest release is C# 15 ([09-CSharp15.md](09-CSharp15.md)).

The official C# 14 feature list: **extension members**, **null-conditional assignment**, **`nameof` with unbound generic types**, **more implicit conversions for `Span<T>`/`ReadOnlySpan<T>`**, **modifiers on simple lambda parameters**, **`field`-backed properties**, **`partial` events and constructors**, **user-defined compound assignment operators**, and **new preprocessor directives for file-based apps**. Sections below marked *(earlier version)* are context, not C# 14 features.

---

## The `field` keyword — backing field without ceremony

```csharp
public class Person {
    public string Name {
        get;
        set => field = value?.Trim() ?? "";   // C# 14 — refer to compiler-generated backing field
    }

    public int Age {
        get => field;
        set {
            if (value < 0) throw new ArgumentOutOfRangeException(nameof(value));
            field = value;
        }
    }
}
```

Before C# 14, if you wanted custom getter/setter logic, you had to declare an explicit private field:

```csharp
// Pre-C# 14
private string _name = "";
public string Name {
    get => _name;
    set => _name = value?.Trim() ?? "";
}
```

C# 14's `field` keyword is a **contextual keyword** that refers to the compiler-generated backing field inside an accessor. The compiler:
- Generates the backing field automatically (private, mangled name).
- Lets you read/write it via `field`.
- Falls back to auto-implemented behavior in any accessor that doesn't reference `field`.

**Hybrid auto-properties** — you can mix custom and auto:

```csharp
public string Name {
    get;                                       // auto getter
    set => field = value?.Trim() ?? "";        // custom setter writes to backing field
}
```

### Breaking change risk

`field` was a common variable name. In C# 14, **inside a property accessor**, `field` resolves to the backing field. If you had a local variable or parameter named `field`, you must rename or use `@field`.

The compiler emits a warning for ambiguous use.

### Internals

The compiler emits:
```csharp
private string <Name>k__BackingField;
public string Name {
    get => <Name>k__BackingField;
    set => <Name>k__BackingField = value?.Trim() ?? "";
}
```

Same as before — just hidden naming.

See [Chapter 02 §03](../02-OOP/03-Properties.md).

---

## Extension members — properties, operators, statics

C# 3 introduced extension methods. C# 14 generalizes them into **extension members**: extension **properties**, **operators** and **static members** (extension **indexers** followed in C# 15, see [09-CSharp15.md](09-CSharp15.md#extension-indexers)).

```csharp
public static class StringExtensions
{
    extension(string s)                                   // instance extensions: a named receiver
    {
        public bool IsBlank => string.IsNullOrWhiteSpace(s);   // extension property
        public string Truncate(int max) =>                     // extension method (new syntax)
            s.Length <= max ? s : s[..max] + "…";
    }

    extension(string)                                     // static extensions: no receiver name needed
    {
        public static string Repeat(char c, int count) => new string(c, count);   // extension static method
    }
}

public readonly record struct Money(decimal Amount, string Currency);

public static class MoneyExtensions
{
    extension(Money)
    {
        public static Money operator *(Money m, decimal factor) => m with { Amount = m.Amount * factor };   // extension operator
    }
}

// Usage
string s = "  ";
bool blank = s.IsBlank;                 // property syntax: no ()
string line = string.Repeat('-', 20);   // called on the TYPE, like a real static
Money price = new(10m, "EUR");
Money doubled = price * 2m;             // operator on a type you don't own
```

An `extension(Receiver)` block scopes all its members as extensions of that type. Existing `this`-parameter extension methods keep working, and the two styles can coexist (they compile to compatible static methods).

### Why this matters

Before C# 14, you could only add **methods**:
```csharp
public static bool IsEmpty(this string s) => s.Length == 0;
// Usage: s.IsEmpty()   // ⚠ method call, not property
```

Now `s.IsEmpty` reads like a real property. This makes LINQ-style fluent code more natural.

### Operators

```csharp
public static class VectorExtensions {
    extension(Vector v) {
        public static Vector operator +(Vector a, Vector b) => new(a.X + b.X, a.Y + b.Y);
    }
}
```

Useful for adding operator support to existing types (e.g., adding `+` to library types that don't define it).

### Limitations

- Extension members participate in normal overload resolution.
- Cannot access private state of the extended type.
- Cannot override existing members (real members win).

See [Chapter 02 §08](../02-OOP/08-Interfaces.md) for context.

---

## Null-conditional assignment `?.=` and `?[..] =`

```csharp
person?.Name = "Alice";        // C# 14 — assign only if person is non-null
list?[0] = 42;                 // C# 14 — assign only if list is non-null
dict?["key"] = value;          // C# 14
```

Pre-C# 14:
```csharp
if (person is not null) person.Name = "Alice";   // 3 keywords
```

C# 14 makes this a single expression. Equivalent to:
```csharp
_ = person is not null ? person.Name = "Alice" : default;
```

The RHS is evaluated only if the LHS target is non-null. Useful for optional updates.

### Compound forms

```csharp
counter?.Count += 1;           // increment only if counter is non-null
flags?.Mask |= 0x10;           // bitwise update on possibly-null target
```

Each of `+=`, `-=`, `*=`, etc. work with `?.`.

### Pitfall

```csharp
list?[GetIndex()] = value;
```

If `list` is null, `GetIndex()` is **not** called. The whole right-hand expression is skipped. Avoid side effects in the index expression if you care about ordering.

---

## `params ReadOnlySpan<T>` *(earlier version: C# 13)* and how C# 14 interacts with it

`params` collections, including `params ReadOnlySpan<T>`, are a **C# 13** feature ([06-CSharp13.md](06-CSharp13.md)). C# 14's **implicit span conversions** (next section) make span overloads apply in more places. For example, an array argument now converts implicitly to a `ReadOnlySpan<T>` parameter, and overload resolution prefers span overloads when they're the better conversion, which avoids allocations.

```csharp
void Log(params ReadOnlySpan<object> args) { ... }

Log("a", 1, true);   // stack-allocated span — zero heap alloc
```

The BCL added many overloads. `string.Concat`, `StringBuilder.Append`, etc., now have `ReadOnlySpan` overloads.

---

## First-class `Span<T>` conversions

```csharp
int[] arr = [1, 2, 3];
ReadOnlySpan<int> span = arr;            // implicit
Span<int> writeSpan = arr;               // implicit

void Process(ReadOnlySpan<int> data) { }
Process([1, 2, 3]);                       // collection expression → ReadOnlySpan
Process(arr);                             // array → ReadOnlySpan
Process(new[] { 1, 2, 3 });               // array → ReadOnlySpan
```

C# 14 made `Span<T>` / `ReadOnlySpan<T>` first-class in the type system:
- Implicit conversions from arrays.
- Implicit conversions from `string` to `ReadOnlySpan<char>`.
- Collection expressions target spans.

Generic methods can take spans as easily as arrays:

```csharp
T First<T>(ReadOnlySpan<T> data) => data[0];

First([1, 2, 3]);                  // works
First(new[] { 1, 2, 3 });          // works
First<char>("hello");              // string → ReadOnlySpan<char>, but here you must name T
```

A huge ergonomics win for span-based APIs.

---

## Unbound generics in `nameof`

```csharp
string name = nameof(List<>);              // C# 14: "List"
string n2 = nameof(Dictionary<,>);         // "Dictionary"
```

Pre-C# 14, you had to write `nameof(List<int>)` even when you didn't care about the type argument.

Helpful in source generators and reflection code that produces type names.

---

## Partial constructors and events

Already had partial methods, classes, properties. C# 14 adds:

```csharp
public partial class Person {
    public partial Person(string name);            // partial declaration

    public partial event EventHandler<string>? NameChanged;
}

public partial class Person {
    public partial Person(string name) {           // partial implementation
        Name = name;
    }

    private EventHandler<string>? _nameChanged;
    public partial event EventHandler<string>? NameChanged { // the implementing part needs add/remove
        add => _nameChanged += value;
        remove => _nameChanged -= value;
    }
}
```

Used by source generators to emit constructors / events while keeping the user-facing class declaration clean.

E.g., the regex source generator can emit a partial constructor that initializes regex state.

See [Chapter 02 §11](../02-OOP/11-NestedAndPartial.md).

---

## User-defined compound assignment operators

C# 14 lets types define `+=`, `-=`, etc., directly, instead of relying on the compiler to expand them via `+`.

```csharp
public class Counter {
    public int Value { get; private set; }
    public void operator +=(int n) => Value += n;   // an INSTANCE operator that returns void
}

Counter c = new();
c += 5;          // calls the operator on c; no new object
```

For mutable reference types, this avoids the "create new instance" pattern when you just want to modify in place. Especially useful for big-number / matrix types where allocation is expensive.

For value types and immutable types, stick with `+` (compiler synthesizes `+=`).

See [Chapter 10 §13](../10-AdvancedLanguage/13-CheckedOperators.md).

---

## File-based apps — `dotnet run app.cs`

```bash
dotnet run app.cs
```

No `.csproj`. No `.sln`. Just a `.cs` file. The dotnet CLI:
1. Synthesizes an implicit project.
2. Restores any `#:package` references.
3. Compiles and runs.

```csharp
// hello.cs
#:package Newtonsoft.Json
#:sdk Microsoft.NET.Sdk
#:property TargetFramework=net10.0

using Newtonsoft.Json;

var obj = new { Name = "Alice" };
Console.WriteLine(JsonConvert.SerializeObject(obj));
```

Pre-C# 14: you needed `csi` (C# interactive) or a script project.

For scripts, demos, and quick experiments, file-based apps replace the verbose project setup. Great for learning, teaching, and one-off automation.

### How it works

The SDK creates a transient project in temp space, compiles via Roslyn, runs the assembly. The `#:` directives are parsed before compilation and influence the synthetic project.

In .NET 10, a file-based app is a **single** `.cs` file. **.NET 11** adds the `#:include` directive to pull in further files ([10-DotNet11.md](10-DotNet11.md)). When a script outgrows the format, `dotnet project convert app.cs` turns it into a regular project. Strictly speaking, file-based apps are an **SDK** feature. The C# 14 part is the `#:` preprocessor directives the compiler now understands (and ignores at compile time).

See [Chapter 00 §04](../00-Introduction/04-FirstProgram.md).

---

## Improved overload resolution and generic inference

The visible change here is the span one. Thanks to the implicit span conversions, overloads taking `ReadOnlySpan<T>`/`Span<T>` participate in resolution for arrays and strings, and they win where they're the better conversion. Occasionally that changes **which** overload is chosen for existing code (for example an extension method on `ReadOnlySpan<T>` now beating one on `IEnumerable<T>`). That's mostly an invisible performance win, and rarely a behavior change worth checking in tests.

---

## Other small wins

### Modifiers on simple lambda parameters

Before C# 14, using `ref`, `in`, `out`, `scoped` or `ref readonly` on a lambda parameter forced you to write **every parameter's type**. C# 14 allows the modifiers on **implicitly typed** parameters when the lambda is target-typed:

```csharp
delegate bool TryParse<T>(string text, out T result);

// C# 13: types required as soon as one parameter has a modifier
TryParse<int> p1 = (string text, out int result) => int.TryParse(text, out result);

// C# 14: modifiers without types; the types come from the delegate
TryParse<int> p2 = (text, out result) => int.TryParse(text, out result);
```

(`params` is still not allowed on a simple lambda parameter.)

### `ref readonly` parameters *(earlier version: C# 12)*

`ref readonly` parameters arrived in **C# 12** ([05-CSharp12.md](05-CSharp12.md)), not C# 14. They're listed here only because they often come up next to the span features.

---

## Performance and runtime (.NET 10)

See [§08](08-DotNet10Runtime.md) for the runtime details. The highlights are **escape analysis** (stack allocation of small arrays, delegates and objects held in non-escaping structs), **array-interface devirtualization**, better **code layout** and **inlining**, and **AVX10.2**. Many apps get faster with no source changes, but measure your own workload.

---

## Migration from C# 13 / .NET 9

Update `<TargetFramework>net10.0</TargetFramework>` and `<LangVersion>14</LangVersion>` (often `LangVersion` is implicit).

Most code compiles unchanged. Watch:
- Variables named `field` in properties — rename or use `@field`.
- Code that relied on overload resolution edge cases that C# 14 tightened.

---

## Adoption tips for C# 14

1. **`field` keyword** — modernize properties with custom logic.
2. **Extension properties** — clean up extension method APIs.
3. **`?.= ` assignment** — replace `if (x is not null) x.Y = ...` patterns.
4. **File-based apps** — replace script projects.
5. **Span-first APIs**: with implicit span conversions, prefer `ReadOnlySpan<T>` overloads for zero-allocation hot paths.
6. **Measure before hand-optimizing**: .NET 10's escape analysis removes some allocations automatically, so check with `[MemoryDiagnoser]` before reaching for `stackalloc`/`ArrayPool`.

---

## Summary of C# 14

**Big wins**:
- `field` keyword.
- Extension members (properties, operators, static members; **indexers** came in C# 15).
- `?.=` null-conditional assignment.
- Span-first generics.
- File-based apps.
- Partial constructors / events.

**Quality of life**:
- Unbound `nameof`.
- Lambda parameter modifiers.
- Improved overload resolution.
- User-defined compound operators.

**Runtime (.NET 10)**:
- Escape analysis + stack allocation (small arrays, delegates).
- Array-interface devirtualization, better code layout and inlining.
- Improved PGO.

C# 14 is the most polished language release since C# 9. Combined with .NET 10's runtime gains and LTS status, it's the recommended baseline for new projects.

→ Next: [08-DotNet10Runtime.md](08-DotNet10Runtime.md)
