# 03b — Delegates, Closures, Events — Coding Questions

> Predict the output / find the bug. Cover the answer, decide, then reveal. (Concepts: [03b-Delegates-Events.md](03b-Delegates-Events.md))

---

### Q1 — The famous closure-in-loop bug
```csharp
var actions = new List<Action>();
for (int i = 0; i < 3; i++)
    actions.Add(() => Console.Write(i));
foreach (var a in actions) a();
```
<details><summary>Answer</summary>

**`333`**. All three lambdas capture the **same variable** `i` (one `i` for the whole `for` loop); by the time they run, `i == 3`. **Fix:** copy to a per-iteration local — `int copy = i; actions.Add(() => Console.Write(copy));` → `012`.
</details>

---

### Q2 — Same loop, but foreach
```csharp
var actions = new List<Action>();
foreach (var x in new[] { 1, 2, 3 })
    actions.Add(() => Console.Write(x));
foreach (var a in actions) a();
```
<details><summary>Answer</summary>

**`123`**. Since C# 5, `foreach` introduces a **fresh loop variable each iteration**, so each closure captures its own `x`. Only the `for` loop shares one variable (Q1).
</details>

---

### Q3 — What's the output?
```csharp
Func<int> f;
int n = 10;
f = () => n;
n = 20;
Console.WriteLine(f());
```
<details><summary>Answer</summary>

**`20`**. Closures capture the **variable**, not its value at capture time. When `f()` runs it reads the current `n`.
</details>

---

### Q4 — Multicast delegate return value
```csharp
Func<int> f = () => 1;
f += () => 2;
f += () => 3;
Console.WriteLine(f());
```
<details><summary>Answer</summary>

**`3`**. A multicast delegate invokes all targets in order, but only the **last** return value is observed (1 and 2 are computed and discarded). Never rely on return values from multicast delegates.
</details>

---

### Q5 — What's the output?
```csharp
Action<string> log  = Console.WriteLine;
Action<string> log2 = s => Console.WriteLine($"[{s}]");
var combined = log + log2;
combined("hi");
```
<details><summary>Answer</summary>

```
hi
[hi]
```
Both run, in subscription order. `Action` returns void, so there is no lost-return-value problem — but note that if `log` **threw**, `log2` would never run.
</details>

---

### Q6 — Event leak: spot it
```csharp
class Publisher { public event Action? OnTick; public void Tick() => OnTick?.Invoke(); }
class Subscriber {
    public Subscriber(Publisher p) => p.OnTick += Handle;   // ?
    void Handle() { }
}
```
<details><summary>Answer</summary>

**Memory leak.** The long-lived `Publisher` holds a reference to each `Subscriber` through the event's invocation list. Subscribers created and discarded in a loop **can never be collected** — they are rooted by the publisher. **Fix:** implement `IDisposable` and `p.OnTick -= Handle`, or use a weak event. ([13-MemoryAndGC.md](13-MemoryAndGC.md))
</details>

---

### Q7 — Why doesn't this unsubscribe?
```csharp
publisher.OnTick += () => Console.WriteLine("tick");
publisher.OnTick -= () => Console.WriteLine("tick");
publisher.Tick();
```
<details><summary>Answer</summary>

**It still prints `tick`.** Each lambda expression creates a **separate delegate instance**; the one being removed is not the one that was added, so `-=` finds no match and silently does nothing. **Fix:** store the handler — `Action h = () => ...; p.OnTick += h; p.OnTick -= h;`
</details>

---

### Q8 — The event race
```csharp
public event Action? Done;
public void Raise() {
    if (Done != null)      // (1)
        Done();            // (2)
}
```
<details><summary>Answer</summary>

Another thread can unsubscribe the last handler between (1) and (2), making `Done` null at the call → **`NullReferenceException`**. **Fix:** `Done?.Invoke()` — it reads the field once into a temporary, and since delegates are immutable that snapshot stays valid. (The detached handler may still run once; that is unavoidable and expected.)
</details>

---

### Q9 — Static lambda (C# 9): what's the point?
```csharp
int factor = 2;
Func<int,int> a = x => x * factor;
Func<int,int> b = static x => x * 2;
```
<details><summary>Answer</summary>

`a` **captures** `factor`, so the compiler generates a closure object and allocates it — every time this code runs. `b` is `static`: capturing is a **compile error**, guaranteeing no closure allocation, and the compiler caches the single delegate instance in a static field. Use `static` lambdas in hot paths to make accidental captures impossible.
</details>

---

### Q10 — Delegate vs expression tree (senior)
```csharp
Func<int,bool>             a = x => x > 5;
Expression<Func<int,bool>> b = x => x > 5;
Console.WriteLine(a(10));
Console.WriteLine(b.Body);
```
<details><summary>Answer</summary>

**`True`** then **`(x > 5)`**. `a` is compiled to executable IL and can only be *called*. `b` is compiled to an **AST you can inspect** — `b.Body` is a `BinaryExpression`. This is exactly how `IQueryable` providers (EF Core) read your lambda and translate it into SQL instead of running it ([04-LINQ.md](04-LINQ.md)). You can turn `b` into `a` with `b.Compile()` — but that uses reflection emit and is not Native AOT friendly.
</details>
