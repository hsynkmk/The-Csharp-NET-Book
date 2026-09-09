# 26 — Reflection & Metaprogramming — Coding Questions

> Predict the output / find the bug. Cover the answer, decide, then reveal. (Concepts: [26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md))

---

### Q1 — Why is this null?
```csharp
class Customer { private string _secret = "x"; public static int Count; }

var t = typeof(Customer);
Console.WriteLine(t.GetField("_secret"));
Console.WriteLine(t.GetField("Count"));
```
<details><summary>Answer</summary>

**Both print nothing (null).** With no `BindingFlags`, reflection looks for **public instance** members only. `_secret` is private; `Count` is static. **Fix:**
```csharp
t.GetField("_secret", BindingFlags.NonPublic | BindingFlags.Instance);
t.GetField("Count",   BindingFlags.Public    | BindingFlags.Static);
```
Missing flags returning `null` instead of throwing is the most common reflection time-sink.
</details>

---

### Q2 — Which exception surfaces?
```csharp
class Svc { public void Go() => throw new InvalidOperationException("boom"); }

var m = typeof(Svc).GetMethod("Go")!;
try { m.Invoke(new Svc(), null); }
catch (Exception ex) { Console.WriteLine(ex.GetType().Name); }
```
<details><summary>Answer</summary>

**`TargetInvocationException`** — not `InvalidOperationException`. Reflection wraps anything the target throws; the real error is in `ex.InnerException`. To rethrow the original with its stack trace intact:
`ExceptionDispatchInfo.Capture(ex.InnerException!).Throw();`
(Note: `MethodInfo.Invoke` on .NET 9+ can behave differently for some paths, but the wrapping behaviour is what interviews expect.)
</details>

---

### Q3 — Find the performance bug
```csharp
public string GetName(object obj) =>
    (string)obj.GetType().GetProperty("Name")!.GetValue(obj)!;

for (int i = 0; i < 1_000_000; i++) GetName(customer);
```
<details><summary>Answer</summary>

`GetType()` **and** the string-based `GetProperty("Name")` lookup run on **every single call** — the lookup, not the `GetValue`, is usually the dominant cost. **Fix (good):** cache the `PropertyInfo` in a `static readonly` field, or per-type in a `ConcurrentDictionary<Type, PropertyInfo>`. **Fix (best):** build a `Func<object,string>` once via `Delegate.CreateDelegate` or a compiled expression and call that — ~5–20 ns instead of ~300.
</details>

---

### Q4 — Open vs closed generic type
```csharp
var t = typeof(List<>);
var a = Activator.CreateInstance(t);                          // (a)
var b = Activator.CreateInstance(t.MakeGenericType(typeof(int))); // (b)
```
<details><summary>Answer</summary>

**(a) throws** `ArgumentException` — `List<>` is an **open** generic type with an unbound parameter; it is a metadata description, not something instantiable. **(b) works** — `MakeGenericType` constructs the **closed** type `List<int>` first. `typeof(List<>)` is what you pass to `MakeGenericType`; `typeof(List<int>)` is what you instantiate.
</details>

---

### Q5 — Do these share an attribute instance?
```csharp
[AttributeUsage(AttributeTargets.Class)]
sealed class TagAttribute : Attribute { public TagAttribute() => Console.WriteLine("ctor"); }

[Tag] class Thing { }

var a = typeof(Thing).GetCustomAttribute<TagAttribute>();
var b = typeof(Thing).GetCustomAttribute<TagAttribute>();
Console.WriteLine(ReferenceEquals(a, b));
```
<details><summary>Answer</summary>

Prints **`ctor`**, **`ctor`**, **`False`**. Attributes are stored as **metadata blobs** (the constructor arguments), and a **new instance is constructed on each retrieval** — they are not cached for you. This is why `GetCustomAttribute` in a hot loop allocates heavily. Cache the result yourself.
</details>

---

### Q6 — Struct vs class with Activator
```csharp
struct S { public int X; }
class  C { public C(int x) { } }

var s = Activator.CreateInstance(typeof(S));   // (a)
var c = Activator.CreateInstance(typeof(C));   // (b)
```
<details><summary>Answer</summary>

**(a) succeeds**, returning a boxed zeroed `S` — every value type has an implicit parameterless "default" form, so no constructor is needed. **(b) throws `MissingMethodException`** — `C` declares only a `C(int)`, so there is no parameterless constructor to call. Use the `Activator.CreateInstance(type, args)` overload.
</details>

---

### Q7 — dynamic: compile or run?
```csharp
dynamic d = "hello";
Console.WriteLine(d.Lenght);     // note the typo
```
<details><summary>Answer</summary>

**Compiles cleanly**, then throws **`RuntimeBinderException`** at runtime: `'string' does not contain a definition for 'Lenght'`. With `dynamic`, all member binding is deferred to the DLR — you trade every compile-time check for runtime flexibility. A second gotcha: `dynamic` **cannot see extension methods**, so `d.Where(...)` on an `IEnumerable` fails even when spelled correctly.
</details>

---

### Q8 — Spot the AOT/trimming bug
```csharp
var type = Type.GetType($"MyApp.Handlers.{name}Handler")!;
var handler = (IHandler)Activator.CreateInstance(type)!;
handler.Handle(msg);
```
<details><summary>Answer</summary>

Works in a normal build; **fails after trimming or in Native AOT** with a null `type` or `MissingMethodException`. The trimmer statically walks reachable code — a type named only by a **runtime-built string** is unreachable, so it is removed, along with its constructor. **Fixes, in order of preference:** register handlers explicitly in a dictionary (`Dictionary<string, Func<IHandler>>`) so the references are real; use a **source generator** to emit that registry; or, as a stopgap, keep the types with `[DynamicDependency]` / `[DynamicallyAccessedMembers]` and a trimmer roots file.
</details>

---

### Q9 — Why is `Expression.Compile()` the wrong fix here? (senior)
```csharp
// "We'll make reflection fast by compiling expression trees at startup."
// Target: a Native AOT published console app.
Func<Customer,string> getName =
    Expression.Lambda<Func<Customer,string>>(body, param).Compile();
```
<details><summary>Answer</summary>

`Expression.Compile()` builds IL **at runtime** via reflection emit — and Native AOT has **no JIT**, so there is nothing to compile the IL. It throws (or silently falls back to a slow interpreter where one is available). Compiled expressions are the right optimization for **JIT-hosted** apps only. For AOT the ladder ends at `Delegate.CreateDelegate` (fine — no emit) or, better, a **source generator** that emits the accessor as real C# at compile time.
</details>

---

### Q10 — What does `[Conditional]` actually remove? (senior)
```csharp
[Conditional("DEBUG")]
static void Trace(string msg) => Console.WriteLine(msg);

Trace(Expensive());     // released build: what happens to Expensive()?
```
<details><summary>Answer</summary>

In a Release build (no `DEBUG`), the compiler removes the **entire call site** — including **evaluating the arguments**, so `Expensive()` never runs. This is different from an `#if` inside the method body (which would still evaluate arguments) and different from an ordinary empty method (which the JIT might inline away, but only after evaluating arguments). It is one of the few genuinely compile-time metaprogramming features built into the language.
</details>
