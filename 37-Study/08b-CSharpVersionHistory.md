# 08b — C# Version History (7 → 15) + .NET 10/11

## ⚡ 30-second answer

You will rarely be asked "what shipped in C# 10" — you will be asked **"what's new in C# lately and what do you actually use?"** The arc is: **C# 7** made the language terser (tuples, `out var`, local functions, first pattern matching); **C# 8** added null-safety and async streams; **C# 9** brought records and immutability; **C# 10–12** cut ceremony (file-scoped namespaces, global usings, raw strings, primary constructors, collection expressions); **C# 11** added `required`, list patterns, and generic math; **C# 13–14** are ergonomics and performance (`params` collections, the `field` keyword, extension members, zero-alloc spans); and **C# 15** (Nov 2026, .NET 11) finally adds **union types** and **closed hierarchies**, so "one of a fixed set of types" is checked by the compiler with exhaustive `switch`. Underneath, .NET has moved steadily toward **compile-time metaprogramming** (source generators) and **AOT-friendly, allocation-free** code.

---

## Core mechanics — version by version

**C# 7 (2017)** — tuples & deconstruction, `out var`, local functions, `is` type patterns and `switch` type cases, expression-bodied everything, `ref` locals/returns, `Span<T>` groundwork, digit separators (`1_000_000`), `throw` expressions.

**C# 8 (2019)** — **nullable reference types**, **async streams** (`IAsyncEnumerable<T>`, `await foreach`), **default interface methods**, `using` declarations, `await using`/`IAsyncDisposable`, switch *expressions*, ranges and indices (`x[1..^1]`, `^1`), static local functions.

**C# 9 (2020)** — **records**, `init`-only setters, **top-level statements**, target-typed `new()`, pattern enhancements (`and`/`or`/`not`, relational), `static` lambdas, covariant returns, source generators arrive.

**C# 10 (2021)** — file-scoped namespaces, **global usings** + implicit usings, `record struct`, extended property patterns (`{ A.B: 1 }`), **interpolated string handlers**, `CallerArgumentExpression`.

**C# 11 (2022)** — **`required` members**, **raw string literals** (`"""`), **list patterns** (`[1, .., var x]`), **static abstract interface members** → **generic math** (`INumber<T>`), UTF-8 string literals (`"..."u8`), file-scoped types, generic attributes.

**C# 12 (2023)** — **primary constructors** (all types, not just records), **collection expressions** `[1, 2, ..spread]`, alias any type (`using Point = (int, int);`), default lambda parameters, inline arrays.

**C# 13 (2024)** — **`params` collections** (`params ReadOnlySpan<T>`, `params List<T>` — not just arrays), partial properties and indexers, the dedicated **`System.Threading.Lock`** type (a `lock` on it uses a faster path — see [11-Synchronization-and-MemoryModel.md](11-Synchronization-and-MemoryModel.md)), `\e` escape, `^` index in object initializers, `ref struct` allowed as a generic type argument, better method-group and overload resolution.

**C# 14 (2025, .NET 10 LTS)** — the **`field` keyword** (use the compiler-generated backing field inside an accessor without declaring one), **extension members** (extension *properties*, static members and operators, not just methods), **null-conditional assignment** `?.=` and `?[..] =`, implicit `Span<T>`/`ReadOnlySpan<T>` conversions (so span overloads, including C# 13's `params ReadOnlySpan<T>`, apply more often), unbound generics in `nameof`, modifiers on simple lambda parameters, partial constructors and events, user-defined compound assignment operators, and the `#:` directives for file-based apps (`dotnet run app.cs`).

**C# 15 (Nov 2026, .NET 11 STS)** — **union types** (`public union Pet(Cat, Dog, Bird);` — implicit conversion from each case, exhaustive `switch`, lowered to a struct with an `object? Value`, value-type cases boxed, `default` holds `null`), **closed hierarchies** (`closed` class: implicitly abstract, subclasses only in the same assembly, exhaustive `switch` over direct subtypes), **collection expression arguments** (`[with(capacity: n), .. xs]`, `[with(StringComparer.OrdinalIgnoreCase), ...]`), **extension indexers**, **labeled `break`/`continue`**, non-virtual static interface members on older runtimes, and the **memory-safety rules in preview** ([Chapter 11 §09](../11-ModernFeatures/09-CSharp15.md)).

---

## Comparison tables

| Version | Headline features | The theme |
|---|---|---|
| C# 7 | tuples, `out var`, local functions, pattern matching v1 | terseness, multiple returns |
| **C# 8** | **NRT**, async streams, default interface methods, ranges | null-safety, async everywhere |
| **C# 9** | **records**, `init`, top-level statements, target-typed `new` | immutability, less boilerplate |
| C# 10 | file-scoped namespaces, global usings, `record struct` | tidiness |
| **C# 11** | **`required`**, raw strings, list patterns, **generic math** | safety, expressiveness |
| **C# 12** | **primary constructors**, **collection expressions** | concise types and collections |
| C# 13 | `params` collections, `Lock` type, partial properties, `\e` | ergonomics |
| **C# 14** | **`field` keyword**, **extension members**, `?.=`, span conversions | property/extension ergonomics, zero-alloc |
| **C# 15** | **union types**, **closed hierarchies**, `with(...)` collection args, labeled `break`/`continue` | closed-set modelling with exhaustive checks |

| Runtime era | What changed |
|---|---|
| .NET Core 3.1 → 5/6 | unified platform, tiered compilation, `Span` everywhere in the BCL |
| .NET 7/8 | Native AOT, generic math, dynamic PGO **on by default**, `FrozenDictionary` |
| .NET 9 | **DATAS** on by default for Server GC, `Lock` type, `Task.WhenEach`, `OrderedDictionary<K,V>` |
| **.NET 10 (LTS)** | **escape analysis / stack allocation** of non-escaping objects, array-interface devirtualization, better inlining and code layout, AOT and trimming maturity, post-quantum crypto |
| **.NET 11 (STS)** | **runtime async** (preview: async state machines move into the runtime), x86-64-v2 hardware baseline, Process/Zstandard APIs, MAUI on CoreCLR |

---

## 🪤 Traps & gotchas

- **`field` is a contextual keyword and a breaking-change risk** — if you already have a variable named `field` inside a property accessor, C# 14 changes what it binds to. Rename or use `@field`.
- **Default interface methods are not multiple inheritance of state** — they add default *behavior* only; there are still no interface instance fields, and resolution rules for diamonds are strict.
- **Top-level statements still generate a `Program` class** — it is just implicit, which matters for `WebApplicationFactory<Program>` in integration tests (you may need `public partial class Program { }`) ([28-Testing.md](28-Testing.md)).
- **Global usings are project-wide and invisible** — a name resolving "by magic" is usually an implicit using; they can also cause surprising ambiguity errors.
- **`record struct` is mutable by default** — you must write `readonly record struct` to get the immutability people assume.
- **Language version is tied to the target framework** by default — you cannot simply use C# 14 syntax on a `net8.0` project without an explicit `<LangVersion>`, and some features (generic math, `Lock`) need runtime support that older TFMs lack.
- **A union's `default` is `null`** — an uninitialized union field or array element holds `null`, so an "exhaustive" `switch` without a `null` arm still throws `SwitchExpressionException` at runtime. And value-type cases are **boxed**.
- **`closed` is not `sealed`** — a closed class is implicitly *abstract* and *can* be derived from, but only in the same assembly; and the restriction is not transitive (subclasses must be marked `closed` again).
- **"Newest is best" is the wrong interview answer** — say which features you use and *why*; naming trade-offs (e.g. primary constructors' hidden fields) reads far more senior than reciting a changelog.

---

## ❓ Likely questions

**Q: What's new in the recent versions of C# that you actually use?**
A: Records and pattern matching for domain modelling, NRT for null-safety, collection expressions and primary constructors to cut ceremony, and source generators instead of runtime reflection. Then name a trade-off.

**Q: Which C# version introduced records? NRT? Collection expressions?**
A: Records → 9. NRT → 8. Collection expressions and primary constructors → 12.

**Q: What is generic math and when did it arrive?**
A: C# 11's `static abstract` interface members made `INumber<T>` possible, so you can write arithmetic over any numeric `T` ([03a-Generics.md](03a-Generics.md)).

**Q: What are default interface methods for?**
A: Adding a member to a published interface without breaking every implementer — API versioning, primarily.

**Q: What's the `field` keyword?**
A: C# 14 — access a property's compiler-generated backing field inside its accessor, so you can add trimming/validation logic without declaring a private field.

**Q: What changed in .NET 10 at runtime?**
A: Escape analysis lets the JIT stack-allocate objects that provably do not escape, plus better devirtualization/inlining and AOT maturity — free wins with no code change ([14-Runtime-CLR-JIT.md](14-Runtime-CLR-JIT.md)).

**Q: What's new in C# 15?**
A: Union types and closed hierarchies — both let the compiler know the complete set of cases so `switch` is exhaustive (add a case → every incomplete switch warns). Unions combine *existing, unrelated* types (`union Result(Success, Error)`); `closed` restricts a class family you own. Plus `with(...)` arguments in collection expressions (capacity/comparer), extension indexers, and labeled `break`/`continue`.

**Q: Union type vs closed hierarchy vs enum?**
A: Enum = named integers, no data, never exhaustive. Closed hierarchy = subclasses you declare in your assembly, sharing a base, exhaustive switch. Union = any existing types (even ones you don't own, structs, interfaces) combined into a struct wrapper, exhaustive switch, no shared members, value cases boxed.

**Q: How do you decide whether to adopt a new feature?**
A: Does it remove a class of bug (NRT, `required`), remove real boilerplate (records), or measurably remove allocations (`params ReadOnlySpan<T>`)? If it is only shorter, it is a style question — settle it in `.editorconfig`, not in review.

---

## 🎓 Senior Extra

- **The through-line is compile-time metaprogramming**: source generators (C# 9+) increasingly replace runtime reflection — System.Text.Json source-gen, `LoggerMessage`, `[GeneratedRegex]`, `LibraryImport`. This is what makes trimming and Native AOT viable ([26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md), [29-Interop-and-BuildTooling.md](29-Interop-and-BuildTooling.md)).
- **The second through-line is allocation removal**: `Span<T>` → `ref struct` rules → `params ReadOnlySpan<T>` → `ref struct` as generic arg (C# 13) → first-class span conversions (C# 14). Each version removes another place the old language forced an array allocation ([13-MemoryAndGC.md](13-MemoryAndGC.md)).
- **`System.Threading.Lock` (C# 13)** is more than sugar: `lock` on it uses a dedicated, faster implementation instead of `Monitor` on an object header, and it prevents the classic bug of locking on something publicly reachable.
- **Interpolated string handlers** are why `$"..."` became acceptable in logging hot paths — the handler can skip building the string entirely when the level is disabled.
- **Dynamic PGO** (default since .NET 8) instruments tier-0 code and re-JITs hot methods with real profile data — guarded devirtualization of interface calls is the big win, and it is why microbenchmarks must warm up.
- **LTS cadence**: even-numbered releases are LTS (3 years); odd are STS (**24 months** since .NET 9, previously 18). **.NET 10 is the current LTS**, **.NET 11** (Nov 2026) the current STS; .NET 8 and 9 reached end of support in November 2026 — a practical answer when asked what you would target.
- **Runtime async (.NET 11 preview)** moves the async state machine from compiler-generated classes into the runtime/JIT — same C#, cleaner stack traces, new optimization opportunities. Knowing it exists (and that it's preview) is a strong "I follow the platform" signal.

→ Deeper: [`11-ModernFeatures`](../11-ModernFeatures/README.md) · Related: [08a-AdvancedLanguage.md](08a-AdvancedLanguage.md), [14-Runtime-CLR-JIT.md](14-Runtime-CLR-JIT.md)
