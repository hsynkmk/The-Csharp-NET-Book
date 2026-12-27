# Ambient State & Timers

## What it is

Two everyday families of threading tools that don't fit neatly elsewhere:

1. **Ambient (implicit) state**: data that follows "the current thread" or "the current async flow" without being passed as a parameter. That's `[ThreadStatic]`, `ThreadLocal<T>`, `AsyncLocal<T>`, and the `ExecutionContext` that carries them across `await`.
2. **Timers**: running code periodically or after a delay. That's `PeriodicTimer`, `System.Threading.Timer`, `System.Timers.Timer`, `Task.Delay`, and the testable `TimeProvider` abstraction.

```csharp
private static readonly AsyncLocal<string?> CorrelationId = new();   // flows across await

using var timer = new PeriodicTimer(TimeSpan.FromSeconds(5));       // async, non-overlapping
while (await timer.WaitForNextTickAsync(ct))
    await PollAsync(CorrelationId.Value, ct);
```

## Why it exists

- **Ambient state** solves cross-cutting context, the data every layer needs but nobody wants to pass through 15 method signatures: the current trace span (`Activity.Current`), the logging scope, the culture, a correlation ID, a per-thread scratch buffer. It's also the source of subtle bugs when it doesn't flow where you expect. `[ThreadStatic]` doesn't survive an `await`.
- **Timers** solve "do X every N seconds" and "do Y after a timeout". .NET has accumulated several timer types over 20 years, with different threading behavior. Picking the wrong one causes overlapping callbacks, drift, or a thread blocked forever.

---

## Per-thread state: `[ThreadStatic]` and `ThreadLocal<T>`

Each thread gets its **own** copy of the value:

```csharp
// [ThreadStatic]: a static field with one slot per thread
[ThreadStatic] private static StringBuilder? t_scratch;

static StringBuilder Scratch => t_scratch ??= new StringBuilder(256);   // initialize lazily, per thread

// ThreadLocal<T>: same idea, with a per-thread factory and disposal
private static readonly ThreadLocal<Random> Rng = new(() => new Random());
int r = Rng.Value!.Next();
```

| | `[ThreadStatic]` | `ThreadLocal<T>` |
|---|---|---|
| Declaration | attribute on a `static` field | an object |
| Initializer | **runs once, on the first thread only**. Other threads see `default`, so initialize lazily | **factory runs once per thread** |
| Enumerate all threads' values | no | yes (`trackAllValues: true` → `.Values`) |
| Disposal | n/a | `IDisposable` |
| Speed | fastest (JIT-optimized TLS access) | slightly slower |

The classic `[ThreadStatic]` bug:

```csharp
[ThreadStatic] static int t_count = 10;   // ⚠ only the first thread that touches the type sees 10; others see 0
```

**Per-thread state doesn't flow across `await`.** After an `await`, the continuation may resume on a different thread-pool thread, with different thread-local values. Thread-local storage is for genuinely **thread-bound** data, such as scratch buffers used within one synchronous call, or caches of non-thread-safe objects (the classic case was `Random` before `Random.Shared`, which is thread-safe since .NET 6). On thread-pool threads, it can also keep large objects alive for the life of the process.

---

## Async-flow state: `AsyncLocal<T>` and `ExecutionContext`

**`AsyncLocal<T>`** stores ambient data that flows with the **logical call chain**, across `await`s and thread hops:

```csharp
private static readonly AsyncLocal<string?> CorrelationId = new();

async Task HandleRequestAsync(string id)
{
    CorrelationId.Value = id;          // set at the top of the flow
    await Step1Async();                // flows through awaits...
    await Step2Async();                // ...even when the continuation runs on another thread
}

async Task Step2Async()
{
    await Task.Delay(10);
    Console.WriteLine($"[{CorrelationId.Value}] done");   // still sees the id
}
```

### How it works: `ExecutionContext`

The mechanism underneath is **`ExecutionContext`**, an immutable snapshot of ambient state (all `AsyncLocal` values, plus things like the current culture). The runtime **captures** it when async work is scheduled (`await`, `Task.Run`, `ThreadPool.QueueUserWorkItem`, timer callbacks) and **restores** it when the continuation runs. This is how the framework flows:
- `Activity.Current`, the current distributed-trace span ([14-BCL/03-Diagnostics.md](../14-BCL/03-Diagnostics.md), [26-Observability](../26-Observability/README.md)),
- `ILogger` scopes,
- `CultureInfo.CurrentCulture`/`CurrentUICulture`,
- `IHttpContextAccessor.HttpContext` in ASP.NET Core.

### The rules that bite

1. **It flows *down*, not *up*.** A value set inside an awaited child method is **not** visible to the caller after the `await` returns, because the child ran on a copy-on-write snapshot:

   ```csharp
   async Task ChildAsync() { CorrelationId.Value = "child"; await Task.Yield(); }
   CorrelationId.Value = "parent";
   await ChildAsync();
   Console.WriteLine(CorrelationId.Value);   // "parent"
   ```

   If a child must hand data back, return it, or store a **mutable holder object** in the `AsyncLocal` and mutate the holder.
2. **Every task started from here inherits it.** `Task.Run` or a fire-and-forget task started inside a request carries the request's correlation ID, culture and trace span. That's usually what you want, but it can keep request objects alive.
3. **Setting it isn't free.** Each set creates a new `ExecutionContext`. Use `AsyncLocal` for genuine cross-cutting context, not as a general way to pass variables.

### Suppressing the flow

Sometimes background work should **not** inherit the caller's context, for example a long-lived loop started during a request, which shouldn't pin that request's `Activity`:

```csharp
using (ExecutionContext.SuppressFlow())
{
    _ = Task.Run(BackgroundLoopAsync);   // starts with an empty ExecutionContext
}
```

`ThreadPool.UnsafeQueueUserWorkItem` and the `Unsafe*` registration APIs also skip the capture. They're used by infrastructure code for performance.

---

## Timers

### `PeriodicTimer` (.NET 6+): the modern default

```csharp
using var timer = new PeriodicTimer(TimeSpan.FromSeconds(5));
while (await timer.WaitForNextTickAsync(stoppingToken))   // false when disposed; throws if token cancels
{
    await PollAsync(stoppingToken);
}
```

- **Async**: no thread is blocked while waiting.
- **No overlap**: you control the loop, so the next tick can't start while the previous work is running. If the work takes longer than the period, the ticks that were missed coalesce into a single pending tick, so there's no burst of catch-up runs.
- **No drift accumulation**: ticks are scheduled on the period, not "period after the work finished".
- **Cancellable** through the token. `timer.Period` can be changed at runtime (.NET 8+).

This is the right primitive for a polling loop inside a `BackgroundService` ([25-BackgroundProcessing/02-BackgroundService.md](../25-BackgroundProcessing/02-BackgroundService.md)).

### `System.Threading.Timer`: callback-based

```csharp
var t = new Timer(_ => DoWork(), state: null, dueTime: TimeSpan.Zero, period: TimeSpan.FromSeconds(5));
// ...
await t.DisposeAsync();          // or t.Change(Timeout.Infinite, Timeout.Infinite) to pause
```

- Callbacks run on **thread-pool threads** and **can overlap**. If `DoWork` takes 7 s with a 5 s period, two callbacks run concurrently. Guard re-entrancy yourself (an `Interlocked` flag) or use a one-shot timer that re-arms itself at the end of the callback.
- An unhandled exception in the callback **crashes the process**, so wrap the body in `try/catch`.
- **Keep a reference** to the timer. A `Timer` that nothing references can be garbage-collected, and it silently stops firing.

### `System.Timers.Timer`

An older, component-style wrapper (`Elapsed` event, `AutoReset`, `SynchronizingObject` for UI marshalling). Its `Elapsed` handler **swallows exceptions** silently. Prefer `PeriodicTimer` in new code.

### UI timers

`System.Windows.Forms.Timer`, WPF's `DispatcherTimer` and MAUI's `IDispatcherTimer` raise their ticks **on the UI thread**. Use them for UI updates, and never for heavy work.

### `Task.Delay` and timeouts

```csharp
await Task.Delay(TimeSpan.FromSeconds(2), ct);                 // one-shot async delay
var result = await SomeOperationAsync().WaitAsync(TimeSpan.FromSeconds(5), ct);   // timeout (.NET 6+)
```

`WaitAsync` stops *waiting* after the timeout. It **doesn't cancel the underlying operation**, so pass a token to the operation too ([05-Cancellation.md](05-Cancellation.md)).

### Testable time: `TimeProvider` (.NET 8+)

All of the above read the real clock, which makes code hard to test. `TimeProvider` abstracts the clock **and timers**:

```csharp
public sealed class Poller(TimeProvider time)
{
    public async Task RunAsync(CancellationToken ct)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromMinutes(1), time);   // .NET 8+ overload
        while (await timer.WaitForNextTickAsync(ct)) { /* ... */ }
    }
}
// Production: new Poller(TimeProvider.System)
// Tests:      FakeTimeProvider (Microsoft.Extensions.TimeProvider.Testing) + fake.Advance(TimeSpan.FromMinutes(1))
```

`Task.Delay(span, timeProvider)`, `CancellationTokenSource(span, timeProvider)` and `timeProvider.CreateTimer(...)` accept a provider too. See [14-BCL/02-DateTimeAndTime.md](../14-BCL/02-DateTimeAndTime.md).

| Timer | Async | Overlap | Thread | Use for |
|---|---|---|---|---|
| `PeriodicTimer` | ✅ | ❌ (you control the loop) | your async flow | periodic work in services (default) |
| `System.Threading.Timer` | ❌ (callback) | ⚠️ yes | thread pool | lightweight periodic callbacks, one-shots |
| `System.Timers.Timer` | ❌ (event) | ⚠️ yes (`AutoReset`) | thread pool / sync object | legacy component code |
| UI timers | ❌ | ❌ | UI thread | UI updates |
| `Task.Delay` / `WaitAsync` | ✅ | n/a | — | one-shot delays and timeouts |

---

## Other coordination primitives

The locks and semaphores have their own files ([09-LockingPrimitives.md](09-LockingPrimitives.md), [10-Semaphores.md](10-Semaphores.md), [11-Interlocked.md](11-Interlocked.md)). Two less common primitives complete the toolbox:

```csharp
// CountdownEvent: wait until N signals have arrived
using var done = new CountdownEvent(3);
for (int i = 0; i < 3; i++) ThreadPool.QueueUserWorkItem(_ => { Work(); done.Signal(); });
done.Wait();                                          // blocks until count reaches 0

// Barrier: N participants move through phases in lock-step
using var barrier = new Barrier(participantCount: 4, b => Console.WriteLine($"phase {b.CurrentPhaseNumber} done"));
// each worker: ComputePart(); barrier.SignalAndWait(); ComputeNextPart(); barrier.SignalAndWait();
```

Both **block threads**, so use them only in CPU-bound, thread-based code, never inside async request handling. For async coordination use `Task.WhenAll`, `SemaphoreSlim.WaitAsync` or `Channel<T>`.

---

## Common bugs

### `[ThreadStatic]` field initializer

The initializer runs only once (for the first thread). Every other thread sees `default`. Initialize lazily on first access.

### Thread-local state across `await`

`ThreadStatic`/`ThreadLocal` values don't follow the async flow, so after an `await` you may read another request's value. Use `AsyncLocal<T>`.

### Expecting `AsyncLocal` changes to flow back to the caller

Changes made in an awaited child are invisible to the parent afterwards. Return the value, or mutate a holder object.

### Leaking request context into background work

A task started from a request inherits its `ExecutionContext`, which can keep the request's objects and trace span alive. Use `ExecutionContext.SuppressFlow()` for long-lived background loops.

### Overlapping `Timer` callbacks

The callback `Timer` fires on schedule whether or not the previous callback has finished. Use `PeriodicTimer`, or guard against re-entrancy.

### Timer collected by the GC

A `System.Threading.Timer` held only by a local variable can be collected, and it stops firing. Keep it in a field and dispose it deliberately.

### Exceptions in timer callbacks

An exception in a `Threading.Timer` callback crashes the process, while `Timers.Timer` silently swallows it. Catch and log inside the callback.

### Blocking coordination primitives in async code

`CountdownEvent.Wait`, `Barrier.SignalAndWait` and `ManualResetEvent.WaitOne` block thread-pool threads and cause starvation ([18-ThreadPoolInternals.md](18-ThreadPoolInternals.md)). Use the async equivalents.

---

## Performance notes

- `[ThreadStatic]` access is a few nanoseconds (inlined TLS). `ThreadLocal<T>.Value` is slightly slower. `AsyncLocal<T>.Value` reads are cheap, but **writes** allocate a new `ExecutionContext`.
- Each captured `ExecutionContext` is a reference copy, which is cheap when unchanged. Many `AsyncLocal` writes on a hot path show up as allocations.
- `PeriodicTimer` and `Task.Delay` sit on the runtime's shared timer queue, which is efficient even with thousands of timers. Don't create a dedicated thread with `Thread.Sleep` loops.

## When to use what

- **Correlation/trace/culture context** → `AsyncLocal<T>` (or better, use `Activity` and logging scopes, which already flow).
- **Per-thread scratch buffers in synchronous code** → `[ThreadStatic]` with lazy initialization, or `ThreadLocal<T>`.
- **Periodic background work** → `PeriodicTimer` inside a `BackgroundService`, with an injected `TimeProvider`.
- **One-shot delays and timeouts** → `Task.Delay`, `WaitAsync`, `CancellationTokenSource.CancelAfter`.

---

## Summary

- **`[ThreadStatic]` / `ThreadLocal<T>`** give per-thread storage. They don't flow across `await`. `[ThreadStatic]` initializers run only once.
- **`AsyncLocal<T>`** flows with the logical async call chain through **`ExecutionContext`** (captured at `await`/`Task.Run`, restored on the continuation). It flows *down*, not back up. Suppress the flow for long-lived background work.
- **`PeriodicTimer`** is the modern async, non-overlapping periodic timer. The callback `Threading.Timer` can overlap, can be garbage-collected, and crashes the process on exceptions. `Timers.Timer` swallows exceptions.
- **`TimeProvider`** makes delays, timers and timeouts testable with `FakeTimeProvider`.
- `CountdownEvent`/`Barrier` are blocking, thread-based coordination. In async code use `WhenAll`, `SemaphoreSlim.WaitAsync` and channels instead.

→ Next: [20-AsyncRecipes.md](20-AsyncRecipes.md)
