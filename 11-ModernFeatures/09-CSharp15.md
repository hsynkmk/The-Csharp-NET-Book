# C# 15 (.NET 11, November 2026)

> The newest release. **Union types** and **closed hierarchies** finally give C# first-class "one of a fixed set" modelling with compiler-checked exhaustive `switch`. Also: **collection expression arguments** (`with(...)`), **extension indexers**, **labeled `break`/`continue`**, non-virtual static interface members on older runtimes, and a **preview** of the new memory-safety rules.

C# 15 ships with the **.NET 11 SDK** and is the default language version for projects targeting `net11.0`. **Every feature except the memory-safety rules is generally available.** They don't need `<LangVersion>preview</LangVersion>`. .NET 11 is an **STS** (Standard Term Support, two years) release. The current **LTS** is still .NET 10 / C# 14 ([07-CSharp14.md](07-CSharp14.md)).

| Feature | Status | One-liner |
|---|---|---|
| [Union types](#union-types) | GA | `public union Pet(Cat, Dog, Bird);`: a value that is exactly one of a fixed set of types |
| [Closed hierarchies](#closed-hierarchies) | GA | `public closed record class Shape;`: subclasses only in the same assembly, so `switch` is exhaustive |
| [Collection expression arguments](#collection-expression-arguments-with) | GA | `[with(capacity: 100), .. items]`, `[with(StringComparer.OrdinalIgnoreCase), "a"]` |
| [Extension indexers](#extension-indexers) | GA | indexers inside C# 14 `extension(...)` blocks |
| [Labeled `break` / `continue`](#labeled-break-and-continue) | GA | `continue outer;` / `break outer;` |
| [Static interface members on older runtimes](#non-virtual-static-interface-members-on-older-runtimes) | GA | non-virtual `static` interface members no longer require new runtime support |
| [Memory safety rules](#memory-safety-rules-preview) | **Preview** | pointers without `unsafe` for safe operations, `unsafe(expr)`, the `safe` keyword |

---

## Union types

### What it is

A **union type** declares a value that holds **exactly one of a fixed set of other types**, the *case types*:

```csharp
public record class Cat(string Name);
public record class Dog(string Name, string Breed);
public record class Bird(string Name);

public union Pet(Cat, Dog, Bird);
```

A `Pet` is a `Cat`, *or* a `Dog`, *or* a `Bird`, and nothing else. The compiler knows the full list, so:
- each case type **converts implicitly** to the union,
- `switch` over a union is checked for **exhaustiveness**: forget a case and you get a warning, while handling all of them needs no discard arm.

```csharp
Pet pet = new Dog("Rex", "Labrador");          // implicit union conversion

string name = pet switch
{
    Dog d  => d.Name,
    Cat c  => c.Name,
    Bird b => b.Name,
    // no `_ =>` needed: every case type is handled
};
```

### Why it exists

Before C# 15, "one of these types" had to be faked. Each workaround had a real cost:

| Workaround | Problem |
|---|---|
| `object` + type tests | no compile-time list of cases; a missing case is a runtime bug |
| abstract base class + subclasses | only works for types **you** define and can make inherit; anyone can add subclasses, so `switch` is never exhaustive |
| marker interface | same: open to new implementers, not exhaustive |
| `OneOf<T1, T2, T3>` NuGet libraries | positional (`T0`, `T1`…), awkward `Match` lambdas, no language-level patterns |
| hand-written tagged struct | lots of boilerplate, easy to get wrong |

Unions let you combine **existing, unrelated types**, including types you don't own, value types, and interfaces, into one closed set. They're the C# counterpart of F# discriminated unions, Rust `enum`s, TypeScript union types and Java sealed interfaces. The typical uses:
- **result types**: `union Result<T>(Success<T>, Error)`,
- **messages and events**: `union OrderEvent(OrderPlaced, OrderPaid, OrderShipped)`,
- **option types**: `union Option<T>(None, Some<T>)`,
- **API payloads** that legitimately have several shapes,
- **state machines** whose states carry different data.

### Syntax

```csharp
// The basic form: a list of case types
public union Pet(Cat, Dog, Bird);

// Generic unions
public record class None;
public record class Some<T>(T Value);
public union Option<T>(None, Some<T>);

// Value types, interfaces, nullable types and other unions are allowed as cases
public union Number(int, long, double);
public union Shape(ICircle, IRectangle);
public union NullablePet(Cat?, Dog, Bird);

// A body is allowed (methods, properties, interfaces)
public union Result<T>(T, Error) : IFormattable
{
    public bool IsSuccess => Value is T;
    public string ToString(string? format, IFormatProvider? provider) => Value?.ToString() ?? "";
}
```

The grammar is `[modifiers] [partial] union Name[<T...>](CaseType, CaseType, ...) [: interfaces] [where ...] { members }` or `;`.

**Case types** can be any type that converts to `object`: classes, records, structs, interfaces, type parameters, nullable types, and other unions. Cases may **overlap** (for example `Animal` and `Dog`) and unions may **nest**.

### Creating values

Each case type has an **implicit conversion** to the union, so you usually just assign:

```csharp
Pet a = new Cat("Tom");                 // implicit conversion: Cat → Pet
Pet b = new Pet(new Dog("Rex", "Lab")); // explicit: the generated constructor for the Dog case

Pet Adopt(bool likesBirds) => likesBirds ? new Bird("Tweety") : new Cat("Tom");   // target-typed
```

The usual "better conversion" rules pick the case. With overlapping cases `union Pet2(Animal, Dog)`, a `Dog` value goes to the `Dog` case because it's the more specific match. If a value converts **equally well** to more than one case type, the conversion is **ambiguous** and the compiler reports an error. For example, a class that implements both `IReadable` and `IWritable` assigned to `union Access(IReadable, IWritable)`. Construct explicitly in that case: `new Access((IReadable)x)`. A user-defined implicit conversion on the union takes priority over the built-in union conversion.

### Consuming values: patterns and exhaustiveness

**Type and declaration patterns look *inside* the union**, at its current case value, not at the union struct itself:

```csharp
static string Describe(Pet pet) => pet switch
{
    Dog { Breed: "Labrador" } d => $"{d.Name}, a good boy",
    Dog d                        => $"{d.Name} the {d.Breed}",
    Cat c                        => $"{c.Name} the cat",
    Bird b                       => $"{b.Name} the bird",
};

if (pet is Cat cat)
    Console.WriteLine(cat.Name);
```

**Exhaustiveness rules:**
- A `switch` expression that handles **every case type** is exhaustive. There's no warning and no `_` arm needed.
- Leave a case out and you get the usual "switch expression does not handle all possible values" **warning**. If an unhandled value arrives at runtime, a `SwitchExpressionException` is thrown.
- If a case type is **nullable** (`Cat?`), you must also handle `null`:

```csharp
public union NullablePet(Cat?, Dog, Bird);

static string DescribeNullable(NullablePet pet) => pet switch
{
    Cat cat   => cat.Name,
    Dog dog   => dog.Name,
    Bird bird => bird.Name,
    null      => "no pet",
};
```

- **The default value of a union contains `null`.** `default(Pet)`, an uninitialized field, or an array element `new Pet[10][0]` all hold `null`. A `switch` with no `null` arm throws `SwitchExpressionException` for a default union, so add a `null` arm wherever defaults can appear (array elements, fields of structs, deserialized data).

This is the real payoff. **When you add a new case type, every non-exhaustive `switch` in the codebase lights up with a warning**, and the compiler finds the code you forgot to update. Turn the warning into an error (`<WarningsAsErrors>CS8509</WarningsAsErrors>`) to make that guarantee hard.

### How it works: what the compiler generates

A union declaration is **lowered to a `struct`**:
- it's marked with `[System.Runtime.CompilerServices.Union]` and implements `System.Runtime.CompilerServices.IUnion`,
- it has a single `public object? Value { get; }` that holds the current case,
- it has **one public constructor per case type**, which the implicit conversions call.

Roughly:

```csharp
// What `public union Pet(Cat, Dog, Bird);` means (simplified)
[Union]
public struct Pet : IUnion
{
    public Pet(Cat value) => Value = value;
    public Pet(Dog value) => Value = value;
    public Pet(Bird value) => Value = value;
    public object? Value { get; }
}
```

Consequences you should know about:
- **The union itself is a struct** holding one reference. Passing it around costs one pointer-sized copy, with no extra heap allocation for the union wrapper.
- **Value-type cases are boxed.** `union Number(int, long, double)` stores the `int` as a boxed `object`. For hot paths over primitives, a hand-written struct with typed fields may still be faster ([03-TypeSystem/07-BoxingUnboxing.md](../03-TypeSystem/07-BoxingUnboxing.md)).
- **Unions don't synthesize equality, cloning (`with`) or deconstruction**, unlike records. They're a "which one is it?" container, not a data record. Compare their contents (`a.Value`) if you need value semantics, and put the data and equality on the case types (records are ideal).
- **Restrictions in the body**: no instance fields, no auto-properties, no field-like events. No explicitly declared public constructor with a single parameter (that would collide with the case constructors). Any explicit constructor must chain to a generated one with `this(...)`.
- **Custom unions.** Any class or struct marked `[Union]` that follows the same pattern (public single-parameter constructors plus a public `Value` property) is treated as a union type by the compiler. This lets libraries such as `OneOf`-style packages opt in to union conversions and exhaustive patterns.

### Unions vs closed hierarchies vs enums

| | `enum` | **closed hierarchy** (`closed class`) | **union** (`union U(A, B)`) |
|---|---|---|---|
| Cases carry data | no | yes (fields of each subclass) | yes (each case is a full type) |
| Cases are | named constants | subclasses **you declare**, deriving from the base | **any existing types**, unrelated, even ones you don't own |
| Shared base members | — | yes (inherited) | no (only `Value` and members on the union body) |
| Exhaustive `switch` | no (any int is valid) | **yes** | **yes** |
| Representation | integer | reference type (class instances) | struct wrapping `object?` (value cases boxed) |
| Best for | flags, simple states | a family of related types you own (`Shape` → `Circle`, `Square`) | combining unrelated types: results, messages, API payloads |

Rule of thumb: if the cases **are a family you design**, use a **closed hierarchy**. If you're **combining types that already exist** (or that live in different libraries), use a **union**.

### Interop: JSON, ASP.NET Core and older code

- **System.Text.Json (.NET 11)** can serialize and deserialize C# union types: it writes the case value, and it reads by classifying the JSON against the case types ([15-IO/05-SystemTextJson.md](../15-IO/05-SystemTextJson.md)). Design case types with distinguishable shapes, or add a type discriminator, so deserialization isn't ambiguous.
- **ASP.NET Core 11** accepts and returns unions in **JSON bodies** for Minimal APIs and MVC, and describes them as `anyOf` in the generated OpenAPI document. Unions are **not** supported for route, query, header or form binding ([18-AspNetCore](../18-AspNetCore/README.md)).
- **Other .NET languages and older compilers** see an ordinary struct with constructors and a `Value` property, so they can still consume a union-returning API.

### Common bugs

#### Forgetting the `null` arm

A `default` union (array element, uninitialized field, missing JSON property) holds `null`. Without a `null` arm, the "exhaustive" switch throws `SwitchExpressionException` at runtime.

#### Expecting record-style equality

`unionA == unionB` doesn't compare case values the way records do. Compare `Value`, or put the semantics on the case records.

#### Using a union of primitives in a hot loop

Every `int`/`double` case is boxed on assignment. Measure before using `union Number(int, double)` in tight numeric code.

#### Ambiguous conversions

A value that converts equally well to two cases (a type implementing two case interfaces, for example) doesn't compile without an explicit cast or constructor call. Overlapping cases also make patterns order-sensitive: `Animal a =>` before `Dog d =>` makes the `Dog` arm unreachable. Keep case types disjoint where you can.

#### Suppressing CS8509 with `_ =>`

A discard arm makes the switch "exhaustive" forever, so adding a new case no longer warns. That defeats the main benefit. Prefer listing the cases.

### When to use / when to avoid

- **Use** it for results and errors, messages and events, protocol payloads, and state machines whose states carry different data: anywhere a value is "one of these" and every consumer must handle each possibility.
- **Avoid** it when the cases are a type family you own and want to share members (use a closed hierarchy), or for simple named states without data (use an `enum`).

---

## Closed hierarchies

### What it is

The `closed` modifier restricts **direct derivation** from a class to **the same assembly**, and so gives the compiler a complete, known list of direct subtypes:

```csharp
public closed record class GateState;
public record class Closed : GateState;
public record class Open(float Percent) : GateState;
public record class Faulted(string Reason) : GateState;

static string Show(GateState s) => s switch
{
    Closed            => "closed",
    Open(var percent) => $"{percent:P0} open",
    Faulted(var why)  => $"fault: {why}",
    // No warning: every direct descendant of GateState is handled
};
```

### Why it exists

A normal abstract base class is **open**: any assembly can add `class Ajar : GateState`, so the compiler can never prove a `switch` handles every case, and you're forced to add a `_ => throw new UnreachableException()` arm that hides the bugs you'd want caught. `sealed` closes a single class but can't describe "these four subclasses and no others". Java (17, `sealed ... permits`) and Kotlin (`sealed class`) solved this years ago. `closed` is C#'s answer.

### Rules

- A `closed` class is **implicitly `abstract`**. You can't instantiate it, and you **can't combine** `closed` with `sealed`, `static` or an explicit `abstract`.
- `closed` applies **only to classes** (including `record class`), not to structs or interfaces.
- **Direct subtypes must be declared in the same assembly** (and module). Deriving from a closed class in another assembly is a compile-time error.
- **Not transitive**: a class that derives from a closed class **isn't itself closed**. Mark it `closed` again if *its* subclasses should be restricted too.

  ```csharp
  public closed class Shape;
  public closed class Polygon : Shape;        // closed again: its subtypes are restricted too
  public sealed class Triangle : Polygon;
  public sealed class Square : Polygon;
  public sealed class Circle : Shape;
  ```

- **Generic subtypes** that derive directly from a closed class must use **every** one of their type parameters in the base specification. `class D<W> : C<int>` is an error, because otherwise `D<string>`, `D<Guid>`… would be unbounded cases.
- `closed` is a **contextual keyword**. Existing identifiers named `closed` still work, or you can write `@closed`.

### Exhaustiveness

- A `switch` that handles **every direct descendant** is exhaustive, so no `_` arm is needed.
- If the input can be `null` (a nullable reference), handle `null` too.
- A closed class **with no subtypes** isn't considered exhaustively matched by an empty switch.
- Ordering still matters: a `GateState g =>` arm **before** the specific arms makes them unreachable, which is an error.
- A type parameter constrained to a closed class (`where T : GateState`) gets the same exhaustiveness analysis.

### How it works

The compiler marks the class with `[IsClosedType]` and marks its constructors with `[CompilerFeatureRequired("ClosedClasses")]`. Older compilers that don't understand closed classes therefore **can't derive** from them, and the "closed" guarantee holds across compiler versions.

### Breaking-change considerations

- **Adding `closed`** to an existing public class breaks every external subclass.
- **Adding a new derived class** to a closed hierarchy is a source-level breaking change for consumers. Their previously exhaustive switches now warn, and at runtime they hit `SwitchExpressionException`. That's the point, but plan for it: version public closed hierarchies like enums with new members, or keep them internal.

### When to use / when to avoid

- **Use** it for domain types that are a closed family by nature: states, commands, AST nodes, shapes, payment methods. It works especially well with `record class` and positional patterns.
- **Avoid** it on extensibility points that plugins or consumers are meant to subclass, and on public library types you expect to grow often.

---

## Collection expression arguments (`with(...)`)

### What it is

C# 12 collection expressions (`[1, 2, 3]`, `[.. a, .. b]`) couldn't pass constructor arguments, so there was no way to set a **capacity** or a **comparer**. C# 15 adds a **`with(...)` element**, which must come **first**, and whose arguments are passed to the collection's constructor (or its `[CollectionBuilder]` method):

```csharp
string[] values = ["one", "two", "three"];

// capacity → List<T>(int capacity)
List<string> names = [with(capacity: values.Length * 2), .. values];

// comparer → HashSet<T>(IEqualityComparer<T>)
HashSet<string> set = [with(StringComparer.OrdinalIgnoreCase), "Hello", "HELLO", "hello"];
// set.Count == 1: all three are equal under OrdinalIgnoreCase

// dictionaries: comparer and/or capacity
Dictionary<string, int> counts = [with(StringComparer.OrdinalIgnoreCase)];
```

### Rules

- `with(...)` must be the **first element**. Anywhere else, it's a compile-time error.
- The arguments are resolved like a constructor call (overload resolution over the target type's accessible constructors), or passed first to a `[CollectionBuilder]` create method, with the `ReadOnlySpan<T>` of elements last.
- **Interface targets** map to known constructors:

  | Target | Allowed `with(...)` arguments |
  |---|---|
  | `IEnumerable<T>`, `IReadOnlyCollection<T>`, `IReadOnlyList<T>` | only `with()` (empty) |
  | `ICollection<T>`, `IList<T>` | those of `List<T>()` and `List<T>(int capacity)` |
  | `IDictionary<K,V>`, `IReadOnlyDictionary<K,V>` | none: these interfaces can't be created from a collection expression (CS9174) |

  ```csharp
  IList<int> list = [with(capacity: 100), 1, 2];                      // ✓ new List<int>(100)
  Dictionary<string, int> d = [with(StringComparer.Ordinal)];         // ✓ concrete type
  IDictionary<string, int> i = [with(StringComparer.Ordinal)];        // ❌ CS9174: not constructible
  ```

- **Arrays and spans** don't accept a `with` element at all, not even `with()`.
- `dynamic` arguments are an error. The arguments don't affect the conversion or type inference.
- **Compatibility**: under an older `LangVersion`, `with` inside a collection expression keeps its old meaning. Only C# 15 treats a leading `with(...)` as arguments.

### Why it matters

Presizing (`capacity`) avoids repeated growth-and-copy as elements are added ([07-Collections/02-List.md](../07-Collections/02-List.md)). Comparers are a **correctness** issue, for example case-insensitive keys ([07-Collections/11-EqualityContract.md](../07-Collections/11-EqualityContract.md)). Both previously forced you back to `new HashSet<string>(StringComparer.OrdinalIgnoreCase) { ... }` syntax. Full coverage of collection expressions: [10-AdvancedLanguage/08-CollectionExpressions.md](../10-AdvancedLanguage/08-CollectionExpressions.md).

---

## Extension indexers

C# 14 introduced **extension blocks** (`extension(T receiver) { ... }`) with extension properties, operators and static members ([07-CSharp14.md](07-CSharp14.md)). C# 15 adds **indexers** to the list:

```csharp
public static class SequenceIndexer
{
    extension(IEnumerable<int> sequence)
    {
        public int this[int index] => sequence.ElementAt(index);
    }
}

IEnumerable<int> numbers = Enumerable.Range(1, 10);
int third = numbers[2];        // 3: calls the extension indexer
```

Rules:
- Indexers are always instance members, so the extension block **must declare a named receiver parameter** (`extension(IEnumerable<int> sequence)`, not a receiver-less static block).
- Normal lookup rules apply. A real indexer on the type always wins over an extension indexer.

Use it with care. Indexer syntax suggests O(1) access, and `ElementAt` on an arbitrary `IEnumerable<T>` is O(n). Extension indexers suit types that genuinely support cheap positional or key-based access but lack an indexer, such as wrappers, spans of domain types, or third-party collections.

---

## Labeled `break` and `continue`

Put a **label directly on a loop or `switch` statement**, then target it from an inner loop:

```csharp
outer: for (int row = 0; row < grid.Height; row++)
{
    for (int column = 0; column < grid.Width; column++)
    {
        if (grid[row, column].IsBlocked)
        {
            continue outer;     // next iteration of the OUTER loop
        }

        if (grid[row, column].IsGoal)
        {
            break outer;        // leave BOTH loops
        }
    }
}
```

- **`break label;`** exits the labeled loop **or `switch`**.
- **`continue label;`** continues the labeled **loop** (a `switch` can't be continued).
- Without a label, `break`/`continue` behave exactly as before (innermost loop or switch).

Before C# 15 you needed a flag variable, a `goto`, or extracting the loops into a method and using `return`. The labeled form says exactly what it means. It replaces the last legitimate everyday use of `goto` in C#. See [01-Fundamentals/05-ControlFlow.md](../01-Fundamentals/05-ControlFlow.md).

---

## Non-virtual static interface members on older runtimes

Since C# 8, interfaces can contain static members. Until now, *any* static member in an interface required a runtime that supports default interface members. C# 15 lifts that requirement for **non-virtual static** members, so this compiles for older targets (for example `netstandard2.0` or .NET Framework):

```csharp
public interface IMeasurement
{
    public static double ToMeters(double centimeters) => centimeters / 100;
}
```

Instance default implementations, `static abstract` / `static virtual` members (generic math, [04-Generics/05-StaticAbstractMembers.md](../04-Generics/05-StaticAbstractMembers.md)), and `protected` interface members **still** require runtime support.

---

## Memory safety rules (preview)

> ⚠️ **Preview.** It needs `<LangVersion>preview</LangVersion>`, and the updated rules also need the `updated-memory-safety-rules` feature flag. The design may change before C# 16 / .NET 12, so don't ship production code that depends on it.

C# is evolving its `unsafe` model: **merely having a pointer isn't unsafe; dereferencing one is.** Under the preview:

**No longer requires an `unsafe` context:**
- declaring pointer types and taking an address with `&`,
- the `fixed` statement,
- converting a `stackalloc` to a pointer,
- `sizeof` on any unmanaged type.

**Still requires `unsafe`:** pointer indirection (`*p`), member access through a pointer (`p->X`), element access (`p[i]`), and invoking function pointers.

```csharp
int number = 42;
int* pointer = &number;              // OK under the preview: no unsafe block

int[] numbers = [10, 20, 30];
fixed (int* first = numbers)
{
    // Dereferencing the pointer still requires an unsafe context.
}
```

Two new pieces of syntax:
- **`unsafe(expression)`** marks a single expression as unsafe instead of a whole block: `static readonly int Signature = unsafe(ReadSignature());`. It requires `AllowUnsafeBlocks`.
- **`safe`**, a new contextual keyword, marks `extern` members, and fields in explicit or extended-layout types, as safe to use.

Under the updated rules, `unsafe` on a member means **"callers must be in an unsafe context"**: the obligation moves to the call site, and the compiler records this with `System.Runtime.CompilerServices.MemorySafetyRulesAttribute`. The goal is that "unsafe" annotations become precise and auditable, in the spirit of Rust's `unsafe`. See [09-MemoryPerformance/10-UnsafeCode.md](../09-MemoryPerformance/10-UnsafeCode.md) for the classic model.

---

## Migrating to C# 15

1. Install the **.NET 11 SDK** and retarget to `net11.0`. C# 15 is then the default. On older target frameworks, set `<LangVersion>15</LangVersion>` (features that need runtime or library support, such as union attributes, may require polyfills).
2. **Watch for the contextual keywords** `union`, `closed`, `with` (inside collection expressions) and `safe`. Existing identifiers keep working in most positions; use `@union` / `@closed` where the compiler complains.
3. Find "fake unions" (`OneOf<…>`, `object` + `is` chains, abstract bases with a `_ => throw` arm) and consider replacing them with `union` or `closed`.
4. Replace `new HashSet<string>(StringComparer.OrdinalIgnoreCase) { … }` and presized lists with `with(...)` collection expressions where it reads better.
5. Replace flag-variable or `goto` loop exits with labeled `break`/`continue`.
6. Leave the memory-safety preview off in production code.

---

## Summary

- **Union types** (`union Pet(Cat, Dog, Bird)`) combine existing types into one closed set. They convert implicitly from each case, and `switch` over them is **exhaustive**. They're lowered to a `[Union]` struct implementing `IUnion` with a `Value` property. Value-type cases are **boxed**, the **default is `null`**, and there's **no record-style equality**.
- **Closed hierarchies** (`closed class`) restrict direct derivation to the same assembly, are implicitly abstract and not transitive, and make `switch` over the direct subtypes exhaustive. Adding `closed`, or adding a new subtype, is a breaking change.
- **`with(...)`** as the first element of a collection expression passes constructor arguments (capacity, comparer). It isn't allowed for arrays or spans.
- **Extension indexers** extend C# 14 extension blocks (they need a named receiver). **Labeled `break`/`continue`** target an outer loop or `switch`.
- Non-virtual **static interface members** now work on older runtimes.
- The **memory-safety rules** (pointers without `unsafe` for non-dereferencing operations, `unsafe(expr)`, `safe`) are **preview only**.

→ Next: [10-DotNet11.md](10-DotNet11.md)
