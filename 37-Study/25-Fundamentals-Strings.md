# 25 — Fundamentals: Strings, Parameters, Exceptions

## ⚡ 30-second answer

Three fundamentals interviewers use as warm-ups and then dig into. **Strings** are immutable reference types with value-based `==`; every "modification" allocates a new string, which is why loop concatenation is O(N²) and `StringBuilder` exists. **Parameter passing** is *always by value* by default — for a reference type that means the **reference** is copied, so you can mutate the object but not reassign the caller's variable; `ref`/`out`/`in` change that. **Exceptions** are for exceptional conditions: use `throw;` not `throw ex;` (which resets the stack trace), never swallow with a bare `catch {}`, and prefer the `Try*` pattern for expected failures.

---

## Core mechanics

**Strings are immutable**:
```csharp
string s = "hello";
string t = s;
t += " world";      // allocates a NEW string; s is untouched
// s == "hello", t == "hello world"
```
Concatenating in a loop is **O(N²)** — each `+=` copies everything so far. `StringBuilder` holds a doubling `char[]`, giving amortized O(1) per append. Rule of thumb: **more than ~5–10 concatenations in a loop → `StringBuilder`**. For one or two, `$"..."` is clearer *and* faster (the compiler builds the call directly).

**Interning**: identical *literals* share one instance, so `ReferenceEquals("hello", "hello")` is `true`. Strings built at **runtime** (I/O, `new string`, concatenation of variables) are **not** interned. It is a memory optimization, not a contract — never write logic that depends on it.

**`char` is a UTF-16 code unit, not a character**:
```csharp
"😀".Length          // 2 — a surrogate pair, not 1
```
Use `StringInfo`/`EnumerateRunes` when you need real user-perceived characters.

**The four parameter modes**:
```csharp
void ByValue(int x)      { x = 9; }        // caller unaffected
void ByValue(List<int> l){ l.Add(1);       // ✔ caller SEES this (same object)
                           l = new(); }    // ✘ caller does NOT see this (reference was copied)
void ByRef(ref int x)    { x = 9; }        // caller's variable is reassigned
void Out(out int x)      { x = 9; }        // must assign before returning
void In(in BigStruct s)  { /* read-only, no copy */ }
```

**Exception essentials**:
```csharp
try { ... }
catch (IOException ex) when (ex.HResult == -1) { ... }   // filter: does NOT unwind first
catch (IOException) { throw; }                            // rethrow, stack trace preserved
finally { ... }                                           // always runs (barring StackOverflow/fail-fast)
```
Modern throw helpers cut boilerplate: `ArgumentNullException.ThrowIfNull(x)`, `ArgumentException.ThrowIfNullOrWhiteSpace(s)`, `ObjectDisposedException.ThrowIf(_disposed, this)`.

---

## Comparison tables

| Concat approach | Use when |
|---|---|
| `+` / `$"..."` | a handful of known parts — clearest, compiler-optimized |
| `StringBuilder` | building in a loop / unknown count |
| `string.Join` | joining a collection with a separator |
| `string.Create` + span | hot paths, known length, zero extra allocation |

| Mode | Passes | Must be assigned by caller | By callee |
|---|---|---|---|
| (default) | a copy of the value/reference | yes | no |
| `ref` | an alias to the variable | yes | no |
| `out` | an alias to the variable | no | **yes** |
| `in` | a read-only alias (no copy) | yes | no |

| | `throw;` | `throw ex;` |
|---|---|---|
| Stack trace | **preserved** | **reset to this line** |
| Use | rethrowing in a `catch` | essentially never |

| | `const` | `static readonly` |
|---|---|---|
| Evaluated | compile time | runtime |
| **Baked into callers** | **yes** — a real versioning hazard | no |
| Allowed types | primitives, `string`, `enum`, `null` | anything |

---

## 🪤 Traps & gotchas

- **`throw ex;` destroys the stack trace** — the exception looks like it originated at the rethrow. Use bare `throw;` (or wrap: `throw new XException("context", ex)`).
- **String `==` compares content, but `ReferenceEquals` does not** — and interning makes literals *look* reference-equal, which misleads people into thinking `==` is reference comparison.
- **`s.Replace(...)` / `s.Trim()` return a new string** — calling them without using the result is a no-op, and a classic "find the bug".
- **Passing a reference type is still by value** — you can mutate the object, but reassigning the parameter does not affect the caller. "Objects are passed by reference" is the wrong phrasing.
- **Bare `catch {}` swallows everything**, including bugs. Catch what you can handle; let the rest propagate.
- **`const` values are baked into calling assemblies** — change a public `const` in a library and un-recompiled callers keep the old value. Same hazard applies to **optional parameter defaults**. Use `static readonly` for anything that might change.
- **`finally` runs after the return value is computed** — a `return x++` in `try` returns the *old* value even if `finally` mutates further.
- **Exceptions are expensive to throw** (stack capture, unwinding) but nearly free when not thrown — so never use them for expected control flow (parsing, lookups); use `TryParse`/`TryGetValue`.
- **`string.Empty` vs `""` vs `null`** — use `string.IsNullOrWhiteSpace` for validation; `""` and `null` are different and `.Length` on `null` throws.

---

## ❓ Likely questions

**Q: Why are strings immutable?**
A: Thread-safety without locks, safe sharing/interning, safe use as dictionary keys (hash cannot change), and it lets the runtime intern literals. The cost is an allocation per modification.

**Q: When do you use `StringBuilder`?**
A: When building a string incrementally in a loop or with an unknown number of parts — `+=` in a loop is O(N²). For a fixed handful of parts, interpolation is clearer and faster.

**Q: Is C# pass-by-value or pass-by-reference?**
A: By value by default. For reference types the *reference* is copied — so mutations to the object are visible to the caller, but reassigning the parameter is not. `ref`/`out` pass an alias to the variable itself.

**Q: `ref` vs `out` vs `in`?**
A: `ref` = read/write, must be initialized by the caller. `out` = write-only contract, callee must assign it. `in` = read-only by reference, used to avoid copying large structs.

**Q: `throw` vs `throw ex`?**
A: `throw;` preserves the original stack trace; `throw ex;` resets it to the rethrow point, destroying the diagnostic trail.

**Q: What are exception filters (`when`) good for?**
A: Deciding whether to handle *without unwinding the stack first* — so if the filter returns false, the stack is intact for debugging. Also useful for logging without catching.

**Q: `const` vs `static readonly`?**
A: `const` is compile-time and **baked into consumers**, so changing it needs everyone to recompile. `static readonly` is resolved at runtime and versions safely.

**Q: What does `"😀".Length` return and why?**
A: `2` — `char` is a UTF-16 code unit, and that emoji is a surrogate pair. Length counts code units, not characters.

**Q: Are exceptions slow?**
A: Throwing is expensive (stack capture + unwind); a `try` block that does not throw is essentially free. So use them for exceptional cases, not expected outcomes.

---

## 🎓 Senior Extra

- **Interpolation is not string concatenation**: `$"..."` lowers to `string.Format`, `string.Concat`, or (C# 10+) a **`DefaultInterpolatedStringHandler`** that writes into a pooled buffer. The handler form is why interpolation in modern logging APIs can skip work entirely when the level is disabled ([08a-AdvancedLanguage.md](08a-AdvancedLanguage.md)).
- **`string.Create<TState>(length, state, action)`** builds a string by writing directly into its final buffer — one allocation, no intermediate copies. The fastest option when the length is known.
- **String comparison must be deliberate**: `StringComparison.Ordinal` for identifiers, keys, and protocol values (fast, culture-independent); `OrdinalIgnoreCase` for case-insensitive keys; `CurrentCulture` only for text shown to users. The default for `==` is ordinal, but the default for `string.Compare` and `ToUpper()` is **culture-sensitive** — a real bug source ([27-IO-Serialization.md](27-IO-Serialization.md)).
- **Interned literals live for the process lifetime** in the intern table — `string.Intern` on high-cardinality runtime data is effectively a memory leak.
- **Exception filters run in the first pass** of two-pass SEH exception handling, *before* any `finally` blocks unwind — which is exactly why `when` preserves the faulting stack for a debugger while `catch`-then-rethrow does not.
- **`ExceptionDispatchInfo.Capture(ex).Throw()`** rethrows an exception captured elsewhere (another thread, a stored task) while preserving the original stack trace — this is what `await` uses to give you clean traces instead of `AggregateException` ([10-AsyncAwait.md](10-AsyncAwait.md)).
- **`ref readonly` and `in`** avoid copying large structs but cause **defensive copies** if the struct is not `readonly` — annotate structs `readonly` or the optimization backfires ([01-TypeSystem.md](01-TypeSystem.md)).

→ Deeper: [`../01-Fundamentals/`](../01-Fundamentals/README.md) · Related: [07-Exceptions-Idioms.md](07-Exceptions-Idioms.md), [01-TypeSystem.md](01-TypeSystem.md)
