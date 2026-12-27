# Async Recipes

## What it is

Small, reusable answers to problems that come up in almost every async codebase:

| Problem | Recipe |
|---|---|
| Show progress of a long operation | [`IProgress<T>`](#report-progress) |
| Run an async setup exactly once | [`AsyncLazy<T>`](#run-async-setup-once) |
| Create an object that needs `await` | [async factory](#construct-an-object-asynchronously) |
| Make tasks wait until something is ready | [`AsyncGate`](#wait-for-a-signal) |
| `await` an event or an old callback API | [`TaskCompletionSource`](#turn-an-event-or-callback-into-a-task) |
| Handle results as they finish | [`Task.WhenEach`](#handle-results-as-they-finish) |
| Lock per customer, not for everyone | [`KeyedLock`](#lock-per-key) |
| Wait for all event handlers | [async events](#async-events) |

## Why it exists

`async`/`await` gives you the building blocks, but the class library has no `AsyncLazy`, no async event and no async `ManualResetEvent`. People write their own, and most first versions have the same three bugs: they cache a failure forever, they run other people's code while holding a lock, or they leak an event handler. These versions are short and avoid those bugs.

---

## Report progress

The method takes an `IProgress<T>?` and calls `Report`. The caller decides what to do with it.

```csharp
public async Task ImportAsync(
    IReadOnlyList<Product> products, IProgress<int>? progress = null, CancellationToken ct = default)
{
    for (int i = 0; i < products.Count; i++)
    {
        await SaveAsync(products[i], ct);
        progress?.Report((i + 1) * 100 / products.Count);
    }
}

// In a desktop app: created on the UI thread, so the callback runs on the UI thread too
var progress = new Progress<int>(percent => progressBar.Value = percent);
await ImportAsync(products, progress, ct);
```

`Progress<T>` remembers the `SynchronizationContext` it was created on and posts each report to it. Two things follow:

- `Report` **returns before** the callback has run. The last callbacks can arrive after `ImportAsync` has finished.
- Without a context (console apps, ASP.NET Core), callbacks run on the thread pool, so they can arrive **out of order**, or at the same time. If order matters there, implement `IProgress<T>` yourself and call the action directly:

```csharp
public sealed class SyncProgress<T>(Action<T> handler) : IProgress<T>
{
    public void Report(T value) => handler(value);
}
```

Report a value type or an immutable record. If you report a mutable object, the callback may read it after you've changed it. And don't report 100,000 times: a UI needs perhaps ten updates per second.

---

## Run async setup once

Several requests need the same expensive value: a token, a configuration download, a warmed-up connection. Only the first one should do the work.

`Lazy<Task<T>>` is the well-known one-liner, and it has a trap: if the first attempt fails, the failed task is cached and **every later caller gets the old exception** until the process restarts.

```csharp
public sealed class AsyncLazy<T>(Func<Task<T>> factory)
{
    private readonly Lock _gate = new();
    private Task<T>? _task;

    public Task<T> GetValueAsync()
    {
        lock (_gate)
        {
            if (_task is null || _task.IsFaulted || _task.IsCanceled)
                _task = Task.Run(factory);        // first call, or the last attempt failed
            return _task;
        }
    }
}
```

```csharp
private readonly AsyncLazy<ExchangeRates> _rates = new(() => client.DownloadRatesAsync());

public async Task<decimal> ConvertAsync(decimal amount, string to) =>
    amount * (await _rates.GetValueAsync())[to];
```

- Ten callers at the same moment share **one** download.
- After a failure, the next caller tries again.
- `Task.Run` makes sure the factory's code doesn't run inside the lock.

One caller's cancellation token shouldn't go into the factory, because the work is shared. A caller who can't wait uses `GetValueAsync().WaitAsync(ct)`: it stops waiting, and the download continues for the others.

If the value also has to expire, use `HybridCache` instead. It has the same "one loader" behavior built in ([20-DataAndCaching/05-HybridCache.md](../20-DataAndCaching/05-HybridCache.md)).

---

## Construct an object asynchronously

A constructor can't be `async`. Starting work in it and not waiting is worse, because the object exists before it's usable and the exception gets lost.

Use a private constructor and a static factory method. Then nobody can hold a half-ready object:

```csharp
public sealed class PriceFeed : IAsyncDisposable
{
    private readonly Connection _connection;
    private PriceFeed(Connection connection) => _connection = connection;

    public static async Task<PriceFeed> ConnectAsync(string url, CancellationToken ct = default)
    {
        var connection = await Connection.OpenAsync(url, ct);
        return new PriceFeed(connection);
    }

    public ValueTask DisposeAsync() => _connection.DisposeAsync();
}
```

The built-in DI container can't await a factory. For services, either inject an `AsyncLazy<PriceFeed>`, or do the setup in an `IHostedLifecycleService` before the app starts serving requests ([25-BackgroundProcessing/01-HostedServices.md](../25-BackgroundProcessing/01-HostedServices.md)).

The same thinking applies to **properties**. A property can't be async. If reading it does work each time, make it a method: `GetTotalAsync()`.

---

## Wait for a signal

`ManualResetEventSlim` blocks a thread while it waits. `TaskCompletionSource` gives you the async version: many tasks wait at a gate, and one call lets them all through.

```csharp
public sealed class AsyncGate
{
    private TaskCompletionSource _tcs = NewSource();

    public Task WaitAsync(CancellationToken ct = default) =>
        Volatile.Read(ref _tcs).Task.WaitAsync(ct);

    public void Open() => Volatile.Read(ref _tcs).TrySetResult();

    public void Close()
    {
        var current = Volatile.Read(ref _tcs);
        if (current.Task.IsCompleted)
            Interlocked.CompareExchange(ref _tcs, NewSource(), current);
    }

    private static TaskCompletionSource NewSource() =>
        new(TaskCreationOptions.RunContinuationsAsynchronously);
}
```

A typical use: background workers pause during maintenance (`Close`) and continue afterwards (`Open`).

**Always pass `RunContinuationsAsynchronously`.** Without it, `TrySetResult` runs the waiting code right there, on the thread that called `Open`. If that caller holds a lock, you can get a deadlock that's very hard to find.

For "one signal releases one waiter", use `SemaphoreSlim` with an initial count of 0. For passing data along with the signal, use a `Channel<T>` ([13-Channels.md](13-Channels.md)).

---

## Turn an event or callback into a task

Subscribe, wait, and **always unsubscribe**:

```csharp
public static async Task<string> ScanAsync(this Scanner scanner, CancellationToken ct = default)
{
    var tcs = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
    void OnScanned(object? sender, string code) => tcs.TrySetResult(code);

    scanner.Scanned += OnScanned;
    try
    {
        return await tcs.Task.WaitAsync(ct);
    }
    finally
    {
        scanner.Scanned -= OnScanned;       // also after cancellation or an exception
    }
}

string code = await scanner.ScanAsync(ct);
```

Subscribe **before** you start the operation that raises the event, or you can miss a fast answer. Use the `Try...` methods, because the event may fire twice and a second `SetResult` throws.

Older .NET APIs have their own async styles. All of them can be wrapped:

| Style | Looks like | Wrap it with |
|---|---|---|
| APM (.NET 1.0) | `BeginX` / `EndX`, `IAsyncResult` | `Task.Factory.FromAsync(x.BeginX, x.EndX, arg, null)` |
| EAP (.NET 2.0) | `XAsync()` + `XCompleted` event | `TaskCompletionSource`, as above |
| Callback | `Start(onDone, onError)` | `TaskCompletionSource`: `TrySetResult` / `TrySetException` |
| TAP (today) | `Task<T> XAsync(ct)` | nothing to do |

---

## Handle results as they finish

`Task.WhenAll` waits for the slowest. To use each result as soon as it's there, loop over `Task.WhenEach` (.NET 9+):

```csharp
Task<Quote>[] requests = [.. carriers.Select(c => c.GetQuoteAsync(parcel, ct))];

await foreach (Task<Quote> finished in Task.WhenEach(requests))
{
    try { Show(await finished); }
    catch (HttpRequestException ex) { logger.LogWarning(ex, "One carrier failed"); }
}
```

Each item is already completed, so the inner `await` doesn't wait. It gives you the result or throws that task's exception.

---

## Lock per key

One `SemaphoreSlim(1, 1)` for "update the cart" makes all customers wait for each other. You want one lock **per cart**, and you don't want a million unused semaphores left in a dictionary:

```csharp
public sealed class KeyedLock<TKey> where TKey : notnull
{
    private sealed class Entry
    {
        public readonly SemaphoreSlim Semaphore = new(1, 1);
        public int Users;                       // holders + waiters
    }

    private readonly Dictionary<TKey, Entry> _entries = new();

    public async Task<IDisposable> LockAsync(TKey key, CancellationToken ct = default)
    {
        Entry entry;
        lock (_entries)
        {
            if (!_entries.TryGetValue(key, out entry!)) _entries[key] = entry = new Entry();
            entry.Users++;
        }

        try { await entry.Semaphore.WaitAsync(ct); }
        catch { Leave(key, entry); throw; }

        return new Releaser(this, key, entry);
    }

    private void Leave(TKey key, Entry entry)
    {
        lock (_entries)
            if (--entry.Users == 0) _entries.Remove(key);     // last one out removes the entry
    }

    private sealed class Releaser(KeyedLock<TKey> owner, TKey key, Entry entry) : IDisposable
    {
        private int _disposed;

        public void Dispose()
        {
            if (Interlocked.Exchange(ref _disposed, 1) == 1) return;
            entry.Semaphore.Release();
            owner.Leave(key, entry);
        }
    }
}
```

```csharp
using (await _cartLocks.LockAsync(cartId, ct))
{
    var cart = await LoadAsync(cartId, ct);
    cart.Add(item);
    await SaveAsync(cart, ct);
}
```

This protects **one process**. With two servers behind a load balancer, both can hold "the" lock. Then you need the database (a transaction, a unique constraint or a version check: [19-EFCore/07-Concurrency.md](../19-EFCore/07-Concurrency.md)).

---

## Async events

Raising a normal event with `async` handlers doesn't wait for them. Each handler is `async void`: the publisher continues at the first `await`, and an exception can crash the process.

If the publisher has to wait, use a delegate that returns `Task`, and await **every** handler:

```csharp
public sealed class AsyncEvent<T>
{
    private readonly List<Func<T, CancellationToken, Task>> _handlers = [];

    public void Add(Func<T, CancellationToken, Task> handler)
    {
        lock (_handlers) _handlers.Add(handler);
    }

    public Task InvokeAsync(T args, CancellationToken ct = default)
    {
        Func<T, CancellationToken, Task>[] snapshot;
        lock (_handlers) snapshot = [.. _handlers];
        return Task.WhenAll(snapshot.Select(h => h(args, ct)));     // handlers run concurrently
    }
}
```

A plain `event Func<Order, Task>` has a hidden bug: invoking it calls all handlers, but returns only the **last** one's task. The others run unobserved.

---

## Common bugs

### Caching a failed task

`Lazy<Task<T>>`, a `static Task` field, or `ConcurrentDictionary<TKey, Task<T>>` keep a failed or cancelled task for good. Remove or replace it when it fails.

### `TaskCompletionSource` without `RunContinuationsAsynchronously`

The code after `await` runs inside your `SetResult` call. Pass the flag every time.

### A task that never completes

If any path forgets to call `TrySetResult`, `TrySetException` or `TrySetCanceled`, the caller waits forever, with no thread and no stack to look at. Always offer a token or a timeout through `WaitAsync`.

### `LongRunning` with an async method

`Task.Factory.StartNew(async () => ..., TaskCreationOptions.LongRunning)` creates a dedicated thread that ends at the first `await`. The rest runs on the pool, and you get a `Task<Task>`. For an async loop use `Task.Run`, or better a `BackgroundService`.

---

## Summary

- Report progress through `IProgress<T>`. `Progress<T>` posts to the captured context, and outside a UI its callbacks can arrive out of order.
- Share async setup with an `AsyncLazy<T>` that retries after a failure. Construct objects through an async factory method.
- `TaskCompletionSource` is the adapter for events, callbacks and signals: `RunContinuationsAsynchronously`, `Try...` methods, and unsubscribe in `finally`.
- Lock per key instead of globally, and remember that it only covers one process.
- Events with async handlers need a `Task`-returning delegate and `Task.WhenAll`.

→ Next: [21-DataflowAndRx.md](21-DataflowAndRx.md)
