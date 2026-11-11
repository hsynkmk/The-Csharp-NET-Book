# 03b — Delegates, Lambdas, Closures, Events

## ⚡ 30-second answer

A **delegate** is a type-safe function pointer — an object holding a `Target` (the receiver, `null` for static) plus a method pointer. `Func`/`Action`/`Predicate` are the built-in generic delegates. A **lambda** is an inline delegate that can **capture** enclosing variables — the compiler hoists them into a heap object, forming a **closure**. An **event** is a delegate field with restricted access: outsiders may only `+=`/`-=`, never invoke or overwrite it. The two famous traps: **closures capture variables, not values** (the `for`-loop bug) and **event subscriptions leak memory** (the publisher roots the subscriber).

---

## Core mechanics

**The built-in delegates**:
```csharp
Func<int,int,int> add   = (a, b) => a + b;    // last type param is the RETURN type
Action<string>    log   = Console.WriteLine;  // returns void (method group conversion)
Predicate<int>    isEven = n => n % 2 == 0;   // == Func<int,bool>
```

**Multicast** — `+=` chains an invocation list; invoking runs every target **in order**, but only the **last return value** is observed:
```csharp
Func<int> f = () => 1;  f += () => 2;
f();   // runs both, returns 2
```

**Closures capture the variable, not a snapshot**:
```csharp
int factor = 10;
Func<int,int> f = x => x * factor;
factor = 20;
f(5);          // 100 — reads the CURRENT factor
```
The compiler rewrites `factor` into a field of a generated closure class, so it outlives the method. That is an allocation — one closure object per capture scope.

**Events**:
```csharp
public event EventHandler<OrderArgs>? OrderPlaced;   // field + add/remove accessors
OrderPlaced?.Invoke(this, args);                     // only the declaring type may raise
// outside:  svc.OrderPlaced += Handler;  svc.OrderPlaced -= Handler;
```

**Local functions vs lambdas** — a local function is a real method, not a delegate. It does not allocate unless converted to a delegate, can be recursive, can be `static`, and supports `ref`/`out` and generics:
```csharp
static int Fib(int n) { ... }        // local function: no allocation
Func<int,int> f = n => ...;          // lambda: allocates a delegate (+ closure if capturing)
```

**Expression trees** — `Expression<Func<T,bool>>` compiles the lambda to **data** (an AST) rather than IL, so a provider can inspect and translate it. This is what turns LINQ into SQL ([04-LINQ.md](04-LINQ.md)).
```csharp
Func<int,bool>             code = x => x > 5;   // executable IL
Expression<Func<int,bool>> tree = x => x > 5;   // inspectable AST
```

---

## Comparison tables

| | Delegate | Event |
|---|---|---|
| Who can invoke | anyone holding it | only the declaring type |
| Who can assign (`=`) | anyone | only the declaring type |
| Outside access | full | `+=` / `-=` only |
| Typical use | callbacks, strategy, LINQ | pub/sub notification |

| | Lambda | Local function | Anonymous method |
|---|---|---|---|
| Syntax | `x => x + 1` | `int F(int x) { }` | `delegate(int x) { }` (legacy) |
| Allocates | delegate (+ closure) | only if converted to a delegate | delegate |
| Recursion / generics / `ref` | no | **yes** | no |
| `static` modifier | C# 9+ | yes | no |

---

## 🪤 Traps & gotchas

- **The `for`-loop capture bug** — all closures share the single loop variable:
  ```csharp
  for (int i = 0; i < 3; i++) fns.Add(() => i);   // all return 3
  // fix: int copy = i; fns.Add(() => copy);
  ```
  `foreach` is **safe** since C# 5 — it declares a fresh variable per iteration.
- **Event handler leaks** — the publisher's invocation list references every subscriber. A short-lived subscriber attached to a long-lived publisher can never be collected. Unsubscribe in `Dispose`, or use weak events ([13-MemoryAndGC.md](13-MemoryAndGC.md)).
- **Race on raising an event** — `if (E != null) E(...)` can NRE if the last subscriber detaches between the check and the call. Use `E?.Invoke(...)`, which reads the field once into a temporary.
- **Multicast swallows returns and stops on exception** — if the second of five handlers throws, handlers 3–5 never run. Wrap per-handler if you need isolation.
- **`-=` needs the same target** — `e -= x => Handle(x)` removes nothing; each lambda is a *new* delegate instance. Keep a field for the handler you intend to detach.
- **Async closures extend lifetime** — capturing in an `async` method or iterator keeps the closure (and everything it references) alive across every suspension point.
- **Delegate allocation in hot paths** — a capturing lambda allocates every time the call site runs. The compiler caches non-capturing lambdas; `static` lambdas (C# 9) guarantee no capture.

---

## ❓ Likely questions

**Q: Func vs Action vs Predicate?**
A: `Func<...,TResult>` returns a value (last type arg is the return); `Action<...>` returns void; `Predicate<T>` is just `Func<T,bool>`.

**Q: What is a closure and what exactly does it capture?**
A: A lambda plus the variables it uses from the enclosing scope. It captures the **variable** (hoisted to a heap object), not a copy — so later mutations are visible inside the lambda.

**Q: Delegate vs event?**
A: An event is an encapsulated delegate: outsiders can only subscribe/unsubscribe, not invoke or reassign it. Use events for pub/sub, delegates for callbacks.

**Q: How do event handler memory leaks happen and how do you fix them?**
A: The publisher holds a reference to the subscriber through the delegate. If the publisher outlives the subscriber and nothing unsubscribes, the subscriber stays rooted. Fix: `-=` in `Dispose`, or weak event patterns.

**Q: Classic loop-capture bug?**
A: `for (int i…) fns.Add(() => i)` — all lambdas return the final `i`. Copy to a per-iteration local. `foreach` does not have this problem.

**Q: Lambda vs local function — which and why?**
A: Local function when you do not need a delegate: no allocation, supports recursion/generics/`ref`, and better stack traces. Lambda when an API takes a delegate.

**Q: What is an expression tree?**
A: A lambda compiled into an inspectable data structure instead of executable code, so providers like EF Core can translate it (to SQL) rather than run it.

**Q: What is a `static` lambda for?**
A: It forbids capturing, so the compiler errors if you accidentally close over state — guaranteeing zero closure allocation in hot paths.

---

## 🎓 Senior Extra

- **Delegate internals**: a `Delegate` has `Target` (the closure/receiver instance, `null` for a static method) and a method pointer. `MulticastDelegate` adds an invocation list array. Combining with `+=` **allocates a new delegate** — the list is immutable, which is what makes `E?.Invoke()` safe to read.
- **Closure display classes**: the compiler generates one class per capture scope. A nested scope capturing an outer variable can accidentally keep a *large* object graph alive — a subtle leak in event-heavy or async code.
- **Non-capturing lambdas are cached** into a static field by the compiler, so they allocate once. Capturing ones allocate every time — a real cost in per-request code.
- **Weak events** (`WeakEventManager` in WPF, or a manual `WeakReference` list) break the publisher→subscriber strong link for long-lived publishers.
- **`event` accessors can be customized** (`add`/`remove`) to use a backing `EventHandlerList` — the WinForms trick for types with hundreds of rarely-used events, saving a field each.
- **Expression trees can be compiled at runtime** (`.Compile()`) into a delegate — the basis of fast reflection replacement (build once, cache, then call at near-direct speed). Note `.Compile()` uses reflection emit, so it is **not Native AOT compatible**; source generators are the AOT path ([26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md)).
- **`Delegate.CreateDelegate`** turns a cached `MethodInfo` into a strongly-typed delegate — orders of magnitude faster than repeated `MethodInfo.Invoke`.

→ Deeper: [`../05-DelegatesEvents/`](../05-DelegatesEvents/README.md) · Related: [03a-Generics.md](03a-Generics.md), [04-LINQ.md](04-LINQ.md)
