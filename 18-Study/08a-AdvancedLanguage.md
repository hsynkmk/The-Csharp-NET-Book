# 08a — Advanced Language (records, pattern matching, NRT, modern syntax)

## ⚡ 30-second answer

Modern C# trends toward **immutability, expressiveness, and less boilerplate**. The four features that actually come up: **records** (value-equality data types with `with`-expressions), **pattern matching** (switch expressions, property/list/relational patterns), **nullable reference types** (compile-time-only null analysis), and the ceremony-cutters — **collection expressions** `[..]`, **primary constructors**, **target-typed `new`**, **`required` members**. Know *why* each exists: safer null handling, concise data types, exhaustive branching.

---

## Core mechanics

**Records** (C# 9) — concise types with **value equality**:
```csharp
record Person(string Name, int Age);   // generates Equals/==/GetHashCode/ToString/Deconstruct
var p2 = p1 with { Age = 31 };         // non-destructive copy (SHALLOW)
record struct Point(int X, int Y);     // value type record, no heap allocation
```

**Pattern matching** (C# 7 → 11):
```csharp
string Describe(object o) => o switch {
    null                       => "null",
    int n when n > 0           => "positive",           // guard
    string { Length: > 5 } s   => $"long string {s}",   // property + relational pattern
    [var first, .., var last]  => $"{first}..{last}",   // list pattern (C# 11)
    Point (0, 0)               => "origin",             // positional pattern
    _                          => "other"               // discard
};
```

**Nullable reference types (NRT)** (C# 8) — opt in with `<Nullable>enable</Nullable>`:
```csharp
string  notNull;      // compiler warns if it could be null
string? maybeNull;    // explicitly nullable
maybeNull!.Length;    // null-forgiving: you assert non-null — use sparingly
```
NRT is **compile-time only**: annotations plus flow analysis. It changes no runtime type and inserts no checks.

**Less ceremony**:
```csharp
Dictionary<string,int> d = new();                 // target-typed new (C# 9)
int[] xs = [1, 2, 3];  List<int> ys = [..xs, 4];  // collection expressions + spread (C# 12)
public class Svc(IRepo repo) { }                  // primary constructor (C# 12)
public required string Name { get; init; }        // must be set at init (C# 11)
var json = """{ "a": 1 }""";                      // raw string literal (C# 11), no escaping
ReadOnlySpan<byte> b = "OK"u8;                    // UTF-8 literal (C# 11), no allocation
```

**Caller-info attributes** — the compiler fills these in at the call site, free:
```csharp
void Check(bool c, [CallerArgumentExpression(nameof(c))] string? expr = null)
    => Console.WriteLine(expr);     // Check(x > 5) prints "x > 5"
```

---

## Comparison tables

| | `record class` | `record struct` | `class` |
|---|---|---|---|
| Equality | value | value | reference |
| Heap allocation | yes | no | yes |
| Immutability idiom | `init` / positional | `readonly record struct` | mutable |
| Use for | DTOs, value objects | small immutable values | entities with identity |

| Pattern | Syntax | Notes |
|---|---|---|
| Type | `is string s` | binds on match |
| Property | `{ Age: >= 18 }` | nests: `{ Addr.City: "X" }` (C# 10) |
| Relational | `> 0`, `<= 10` | combine with `and`/`or`/`not` |
| List | `[1, .., var last]` | C# 11; `..` matches any span |
| Positional | `Point(0, 0)` | needs `Deconstruct` |

---

## 🪤 Traps & gotchas

- **NRT is compile-time only** — a non-annotated `string` can still be null at runtime (deserialization, reflection, `default`, `null!`, or any un-annotated library). Annotations are warnings, not guards; keep validating external input ([07-Exceptions-Idioms.md](07-Exceptions-Idioms.md)).
- **`!` (null-forgiving) silences without checking** — every `!` is a claim you are making on the compiler's behalf. Overusing it defeats the whole feature.
- **Records are shallow-immutable** — `record Order(List<Item> Items)` still exposes a mutable list, and `with` copies the *reference*. Use immutable collections for real immutability.
- **`with` on a record class copies the object; on a record struct it copies the value** — the semantics differ.
- **Record equality includes the runtime type** — the generated `EqualityContract` means a `Derived` is never equal to a `Base`, even with identical fields ([06-Equality.md](06-Equality.md)).
- **Non-exhaustive switch expressions throw** `SwitchExpressionException` at runtime — the compiler only *warns*. Add `_`.
- **Primary constructor parameters stay in scope for the whole class** — using one inside a method silently creates a hidden backing field, so the object holds it alive. They are also **mutable** unless you capture them into a `readonly` field.
- **A record's positional parameters are `init`, not `readonly`** — `with` works, but reflection and deserializers can still set them.

---

## ❓ Likely questions

**Q: What problem do records solve?**
A: The boilerplate of immutable data types — one line generates value equality, `GetHashCode`, `ToString`, `Deconstruct`, a copy constructor, and `with`.

**Q: What is NRT and is it enforced at runtime?**
A: Nullable reference types — opt-in compile-time flow analysis that warns about possible nulls. It does **not** change runtime behavior; null can still occur.

**Q: `record` vs `class` vs `struct`?**
A: `record class` = reference type with value equality (DTOs); `record struct` = value type with value equality (small values, no allocation); plain `class` = reference equality, mutable entities.

**Q: What is a switch expression and its risk?**
A: An expression-form switch returning a value, driven by patterns. Risk: a non-exhaustive match throws at runtime — include a discard arm.

**Q: What does `with` do?**
A: Non-destructive mutation — copies the record, changing the named properties. It is a **shallow** copy.

**Q: Why `required` instead of a constructor?**
A: It enforces "must be assigned at initialization" while keeping object-initializer syntax and `init` immutability — no constructor overload explosion.

**Q: Why target-typed `new`?**
A: It avoids repeating the type when the target is already declared: `Dictionary<string,int> d = new();`.

**Q: What are raw string literals and UTF-8 literals for?**
A: `"""` embeds JSON/SQL/regex with no escaping and strips common indentation; `"..."u8` produces a `ReadOnlySpan<byte>` at compile time with no allocation or encoding pass.

---

## 🎓 Senior Extra

- **Records under the hood**: the compiler emits `EqualityContract`, `Equals(T)`, `GetHashCode`, `PrintMembers`, `Deconstruct`, a **protected copy constructor**, and a `<Clone>$` method that `with` calls. Because `EqualityContract` compares runtime types, record inheritance is equality-safe by default.
- **NRT flows through APIs via attributes**: `[NotNullWhen(true)]`, `[MaybeNullWhen(false)]`, `[DisallowNull]`, `[MemberNotNull]` express *conditional* nullability — this is how `TryGetValue` tells the compiler the `out` is non-null when it returns `true`. Annotate your own `Try*` methods the same way.
- **Nullability is metadata, not a type**: it is stored in `NullableAttribute`/`NullableContextAttribute`, so a library compiled without NRT gives you *oblivious* types — no warnings, no safety.
- **Pattern matching lowers efficiently**: constant switches become jump tables, type tests are ordered and deduplicated, and list patterns compile to length checks plus indexer access — readable *and* fast.
- **Interpolated string handlers** (C# 10) make `logger.LogDebug($"...")` **lazy**: the handler can refuse to build the string when the log level is disabled, eliminating the interpolation cost entirely. This is why `$"..."` in modern logging APIs is no longer a performance mistake.
- **`required` + `SetsRequiredMembers`** lets a constructor satisfy required members so callers do not have to.
- **`field` keyword (C# 14)** gives an accessor direct access to the compiler-generated backing field, so "auto-property plus a little logic" no longer needs a manual field.

→ Deeper: [`../10-AdvancedLanguage/`](../10-AdvancedLanguage/README.md) · Related: [08b-CSharpVersionHistory.md](08b-CSharpVersionHistory.md), [06-Equality.md](06-Equality.md)
