# Weak References & `ConditionalWeakTable`

## What it is

A normal reference says "keep this object alive". A **weak reference** says "let me use this object if it still exists". The garbage collector ignores weak references when it decides what's alive.

```csharp
var weak = new WeakReference<Bitmap>(bitmap);

if (weak.TryGetTarget(out Bitmap? image))
    Draw(image);          // still there, and `image` now keeps it alive while you use it
else
    Reload();             // it has been collected
```

There are two tools:

| Tool | Answers |
|---|---|
| `WeakReference<T>` | "Is that object still there?" |
| `ConditionalWeakTable<TKey, TValue>` | "What extra data belongs to this object?" The data lives exactly as long as the object |

## Why it exists

Sometimes a long-lived object has to **know** a short-lived one without **owning** it. An event source knows its listeners. A library wants to remember something about your objects without being the reason they stay in memory. With normal references, both become [memory leaks](13-MemoryLeaks.md).

---

## `WeakReference<T>`

Three rules:

1. **Call `TryGetTarget` once and use the result.** It gives you a strong reference, so the object can't disappear while you work. The old non-generic `WeakReference` invites the mistake `if (w.IsAlive) Use(w.Target)`: the GC can run between the two.
2. **"Alive" doesn't mean "in use".** The target exists until the next GC of its generation. An object in Gen 2 can stay for minutes after the last real reference is gone.
3. **It isn't free.** Each `WeakReference<T>` is an object with a finalizer and a GC handle. It makes no sense for small targets.

There's a second kind for special cases: `new WeakReference<T>(target, trackResurrection: true)` keeps tracking the object until its finalizer has run. You almost never need it.

### Why weak references make a poor cache

The idea sounds perfect: "keep the image until memory is needed". But that's not when the GC runs. It runs when the Gen 0 budget is used up, which in a busy app is **many times per second**. A cached object that nobody else holds is gone after the next collection, even with 50 GB free. So the cache empties exactly when the app is busy.

Use a `MemoryCache` with a size limit and expiration ([20-DataAndCaching/03-IMemoryCache.md](../20-DataAndCaching/03-IMemoryCache.md)). A weak reference helps only as an *addition*: "if somebody still has this object, reuse it instead of loading a second copy".

---

## `ConditionalWeakTable`: attach data to an object

You want to add a field to a class you can't change. A `Dictionary<object, Extra>` keeps every key alive forever. `ConditionalWeakTable` doesn't:

```csharp
public static class RequestTiming
{
    private static readonly ConditionalWeakTable<HttpRequestMessage, Stopwatch> Timers = new();

    public static void Start(HttpRequestMessage request) =>
        Timers.AddOrUpdate(request, Stopwatch.StartNew());

    public static TimeSpan Elapsed(HttpRequestMessage request) =>
        Timers.TryGetValue(request, out var timer) ? timer.Elapsed : TimeSpan.Zero;
}
```

When the request object is collected, its entry goes too. What makes it special:

- **The value may refer back to the key.** In a dictionary with weak keys, a value that points to its key would keep the key alive, and the entry would never go away. Here it works, because the GC itself treats the pair as one unit (an *ephemeron*, exposed as `DependentHandle`).
- **It compares by identity**, never with `Equals`. Two equal records are two different keys.
- It's **thread-safe**, and key and value must be classes.

You use it indirectly all the time: C# extension blocks can't add fields, so libraries that attach state to your objects usually have one of these inside.

---

## Weak events

An event keeps every subscriber alive ([13-MemoryLeaks.md](13-MemoryLeaks.md)). Unsubscribing in `Dispose` is the right fix. In UI code, where views often have no clear end, a weak event is the fallback: the publisher holds its listeners weakly.

```csharp
public sealed class PriceFeed
{
    private readonly List<WeakReference<IPriceListener>> _listeners = [];

    public void Subscribe(IPriceListener listener)
    {
        lock (_listeners) _listeners.Add(new(listener));
    }

    public void Publish(decimal price)
    {
        List<IPriceListener> alive = [];
        lock (_listeners)
            _listeners.RemoveAll(weak =>
            {
                if (!weak.TryGetTarget(out var listener)) return true;    // collected: drop the entry
                alive.Add(listener);
                return false;
            });

        foreach (var listener in alive) listener.OnPrice(price);          // call outside the lock
    }
}
```

Why the interface instead of a delegate? A weak reference to a **delegate** fails: nobody else holds that delegate object, so it's collected at the next GC and the handler silently stops working, even though the view is still open.

Frameworks have this built in: `WeakEventManager` in WPF and .NET MAUI, and `WeakReferenceMessenger` in the CommunityToolkit.Mvvm package.

Keep in mind that a listener continues to receive events **until the GC runs**. A closed window may still react to a price change. If that's a problem, unsubscribe explicitly.

---

## Common bugs

### A cache made of weak references

It loses its content at every collection. Use a bounded `MemoryCache`.

### Checking `IsAlive` first

The object can be collected between the check and the use. Use one `TryGetTarget` call.

### A weak reference to a lambda or delegate

The delegate is collected although its target object is alive. Hold the target weakly, not the delegate.

### Never removing dead `WeakReference` objects

The targets are collected, but the list of `WeakReference` objects keeps growing. Clean it up when you walk through it, as `Publish` does above.

### Testing it in a Debug build

In Debug builds the JIT keeps local variables alive until the end of the method, so `GC.Collect()` seems to have no effect. Create the object in a separate method marked `[MethodImpl(MethodImplOptions.NoInlining)]`, and run the test in Release.

---

## Summary

- A `WeakReference<T>` lets you reach an object without keeping it alive. Call `TryGetTarget` once and use what you get.
- The GC runs far too often for weak references to work as a cache.
- `ConditionalWeakTable` attaches data to an object you don't own. It compares by identity, and the data dies with the object.
- Weak events are a fallback for UI code. The normal answer is still to unsubscribe.

→ Next: [15-GcControlAndTuning.md](15-GcControlAndTuning.md)
