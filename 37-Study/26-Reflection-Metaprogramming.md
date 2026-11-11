# 26 — Reflection & Metaprogramming (attributes, dynamic, source generators)

## ⚡ 30-second answer

**Reflection** reads type metadata at runtime — discovering types, members, and attributes, and invoking them by name. It powers DI containers, serializers, ORMs, and test runners. It costs **100–500× a direct call** (string lookup, `object[]` boxing, no inlining) and it is **invisible to the trimmer and Native AOT**, which cannot see a call made through a string. The modern answer to both problems is **source generators**: move the work to compile time, emit real code, get direct-call speed and full AOT compatibility. Say *"reflection at startup, cached delegates in hot paths, source generators when I can."*

---

## Core mechanics

**The entry point is `Type`**:
```csharp
Type t = obj.GetType();          // runtime type of an instance
Type t2 = typeof(Customer);      // compile-time, no instance needed
var props = t.GetProperties(BindingFlags.Public | BindingFlags.Instance);
var m = t.GetMethod("Save")!;
m.Invoke(obj, new object?[] { arg });     // boxes args + return
```
`BindingFlags` is required to see non-public or static members — `GetMethod("x")` alone finds **public instance** members only.

**Creating instances**:
```csharp
var a = Activator.CreateInstance<Customer>();          // needs a parameterless ctor
var b = (Customer)Activator.CreateInstance(type, arg)!; // ctor args, ~500× slower than new
var c = typeof(List<>).MakeGenericType(typeof(int));    // open → closed generic type
```

**Attributes are just metadata** — inert until something reflects over them:
```csharp
[AttributeUsage(AttributeTargets.Property, AllowMultiple = false)]
sealed class ColumnAttribute(string name) : Attribute { public string Name => name; }

var col = prop.GetCustomAttribute<ColumnAttribute>();   // null if absent
```
Attribute arguments must be **compile-time constants** (primitives, `string`, `Type`, enums, arrays of those).

**`dynamic`** defers binding to runtime via the DLR, with a per-call-site cache:
```csharp
dynamic d = GetThing();
d.Whatever();          // resolved at runtime; typo = RuntimeBinderException, not a compile error
```

**Source generators** are the compile-time alternative — a Roslyn `IIncrementalGenerator` inspects your code during compilation and **adds** new source. The BCL now ships generators for the things that used to need reflection: `System.Text.Json` (`JsonSerializerContext`), `[GeneratedRegex]`, `[LoggerMessage]`, `[LibraryImport]`.

---

## Comparison tables

| Operation | Rough cost | vs direct call |
|---|---|---|
| Direct call | < 1 ns | 1× |
| `MethodInfo.Invoke` | ~150–500 ns | 200–500× |
| `PropertyInfo.GetValue` | ~100–300 ns | ~200× |
| `Activator.CreateInstance(Type)` | ~300–600 ns | ~500× |
| Cached compiled delegate | ~5–20 ns | 5–20× |
| **Source-generated code** | **< 1 ns** | **1×** |

| | Runtime reflection | Source generator |
|---|---|---|
| When it runs | every call / at startup | at compile time |
| Speed | slow, boxing, no inlining | direct call, inlinable |
| Trimming / Native AOT | **breaks** (invisible to the analyzer) | **safe** |
| Debuggable | opaque | it is just generated C# |
| Flexibility | any type, incl. late-loaded plugins | only what the compiler can see |

| | `dynamic` | reflection | `object` + cast |
|---|---|---|---|
| Binding | runtime, DLR-cached | runtime, manual | compile time |
| Typo caught | at runtime | at runtime | at compile time |
| Cost | moderate (cached call site) | high | free |

---

## 🪤 Traps & gotchas

- **Reflection is invisible to the trimmer and Native AOT.** `Type.GetType("MyApp.Thing")` finds nothing if the trimmer removed `Thing` — and you only discover it in the published build. Annotate with `[DynamicallyAccessedMembers]` or `[DynamicDependency]`, or move to a source generator ([29-Interop-and-BuildTooling.md](29-Interop-and-BuildTooling.md)).
- **The lookup is usually the expensive part, not the invoke** — `GetProperty("Name")` on every call is the number-one reflection performance bug. **Cache the `MemberInfo`** in a `static readonly` field or a `ConcurrentDictionary<Type, …>`.
- **`MethodInfo.Invoke` wraps exceptions** in `TargetInvocationException` — the real error is in `.InnerException`. Rethrow with `ExceptionDispatchInfo` to keep the trace.
- **`GetCustomAttribute` allocates a new attribute instance** on (almost) every call — attributes are constructed from metadata on demand, not cached for you. Cache the result.
- **`BindingFlags` omissions** silently return `null` — forgetting `NonPublic` or `Static` is the most common "why is this null" moment.
- **`GetProperties()` order is not guaranteed** — never depend on declaration order for serialization or column mapping.
- **`dynamic` has no IntelliSense and no compile-time checking**; a typo becomes a `RuntimeBinderException` in production. It also cannot see extension methods.
- **`Activator.CreateInstance` on a struct** works without a constructor (returns the zeroed value) — fine, but different from a class, which throws `MissingMethodException` when there is no parameterless ctor.
- **`typeof(List<>)` vs `typeof(List<int>)`** — the open type cannot be instantiated; call `MakeGenericType` first.

---

## ❓ Likely questions

**Q: What is reflection and what is it used for?**
A: Reading type metadata at runtime to discover and invoke members by name. It underpins DI containers, serializers, ORMs, test discovery, and plugin loading.

**Q: Why is reflection slow?**
A: String-based member lookup, `object[]` argument arrays with boxing of value types, visibility checks per invoke, and the JIT cannot inline through `Invoke`.

**Q: How do you make reflection fast?**
A: Cache the `MemberInfo`; then convert to a strongly-typed delegate once (`Delegate.CreateDelegate` or a compiled expression tree) and call that — roughly 5–20 ns instead of 300.

**Q: What are attributes and when do they take effect?**
A: Compile-time metadata attached to declarations. They do nothing on their own — some consumer (the runtime, a framework, or your code) must reflect over them.

**Q: `dynamic` vs `object`?**
A: `object` requires a cast and is checked at compile time; `dynamic` defers all member binding to runtime via the DLR. Use `dynamic` only for genuinely dynamic sources (COM, JSON blobs, IronPython).

**Q: What is a source generator and why does it matter?**
A: A Roslyn component that inspects the compilation and emits additional C# during the build. It replaces runtime reflection with generated direct calls — faster, debuggable, and trim/AOT-safe.

**Q: Why does reflection break Native AOT and trimming?**
A: Both need to statically determine which code is reachable. A member accessed through a runtime string is unreachable as far as the analyzer knows, so it gets trimmed — then fails at runtime.

**Q: How does a DI container resolve constructors?**
A: It reflects over the constructors, inspects parameter types, recursively resolves them, and invokes — typically caching a compiled factory delegate per type so it is done once ([15-DI-Hosting-Config.md](15-DI-Hosting-Config.md)).

---

## 🎓 Senior Extra

- **The fast-reflection ladder**: `MethodInfo.Invoke` (slow) → cached `MemberInfo` (removes lookup) → `Delegate.CreateDelegate<T>` (near-direct, no boxing, works in AOT) → `Expression.Compile()` (flexible, handles property chains and conversions, but uses **reflection emit** so it is **not AOT-safe**) → source generator (fastest, fully AOT-safe). Know where each rung breaks.
- **`[Conditional("DEBUG")]`** removes *call sites* at compile time rather than the method body — a rare compile-time metaprogramming tool built into the language.
- **Caller-info attributes** (`[CallerMemberName]`, `[CallerLineNumber]`, `[CallerArgumentExpression]`) are compiler-filled — zero-cost metadata that replaces what people used to get by walking the stack with reflection.
- **Incremental generators (`IIncrementalGenerator`)** replaced the original `ISourceGenerator` because they cache pipeline stages — a non-incremental generator re-runs on every keystroke and destroys IDE responsiveness. If asked to write one, mention the incremental pipeline and that generators can **add** code but never **modify** existing code.
- **Generators vs analyzers vs weavers**: generators add source; **analyzers** report diagnostics; **IL weavers** (Fody, PostSharp) rewrite IL post-compile — powerful but they break debugging and AOT assumptions, which is why the ecosystem moved to generators.
- **`ExpandoObject` implements `IDictionary<string, object>`**, so "dynamic properties" are really just dictionary entries with `dynamic` sugar; `DynamicObject` lets you intercept member access (`TryGetMember`) for proxies and fluent DSLs.
- **Reflection metadata is cached by the runtime** but `RuntimeType` objects and `MemberInfo` handles are kept alive for the assembly's lifetime — dynamically loading many assemblies (`Assembly.Load` in a loop) leaks unless you use a collectible `AssemblyLoadContext`.

→ Deeper: [`../12-Reflection/`](../13-Reflection/README.md) · Related: [29-Interop-and-BuildTooling.md](29-Interop-and-BuildTooling.md), [08b-CSharpVersionHistory.md](08b-CSharpVersionHistory.md)
