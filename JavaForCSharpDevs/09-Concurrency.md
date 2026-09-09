# 09 — Concurrency

> Maps to C# [08-Concurrency](../08-Concurrency/README.md). **The biggest paradigm shift in the whole guide:** there is no `async`/`await`. Java's answer is **virtual threads** (Java 21+).

---

## ⚡ TL;DR

1. **No `async`/`await`, no `Task`, no state machine.** You write ordinary *blocking* code and run it on a **virtual thread** — the JVM unmounts it from the OS thread while it waits. Same scalability, no function coloring.
2. **`Task<T>` ≈ `CompletableFuture<T>`** for callback/combinator-style async, but you'll reach for it far less than in C#.
3. **`ExecutorService` is the thread pool.** `Executors.newVirtualThreadPerTaskExecutor()` gives you a "one cheap thread per task" model.
4. **No `CancellationToken`.** Cancellation is **interruption** (`Thread.interrupt()` / `Future.cancel(true)`) — cooperative, and clunkier.
5. **`lock` → `synchronized` / `ReentrantLock`; `Interlocked` → `Atomic*`; `volatile` exists** with similar (but JMM-defined) semantics.
6. **Structured concurrency** (`StructuredTaskScope`, finalized in Java 25) is the modern way to fan out and join with proper cancellation.

---

## C# → Java mapping

| C# | Java |
|---|---|
| `Task` / `Task<T>` | `Future<T>` / `CompletableFuture<T>` |
| `Task.Run(f)` | `executor.submit(callable)` / `CompletableFuture.supplyAsync(f, executor)` |
| `await x` | *(none)* — just call the blocking method on a virtual thread |
| `async Task M()` | a plain method that blocks (run it on a virtual thread) |
| `Task.WhenAll(...)` | `CompletableFuture.allOf(...)` / `StructuredTaskScope` |
| `Task.WhenAny(...)` | `CompletableFuture.anyOf(...)` |
| `Task.Delay(ms)` | `Thread.sleep(ms)` (blocking, fine on virtual threads) |
| `Task.FromResult(x)` | `CompletableFuture.completedFuture(x)` |
| `ContinueWith` | `thenApply` / `thenCompose` / `thenAccept` |
| `CancellationToken` | `Thread.interrupt()` / `Future.cancel(true)` |
| `new Thread(...)` | `new Thread(...)` / `Thread.ofVirtual()` |
| `ThreadPool` | `ExecutorService` (`Executors.*`) |
| `lock (obj) { }` | `synchronized (obj) { }` |
| `SemaphoreSlim` | `Semaphore` |
| `Monitor.Wait`/`Pulse` | `obj.wait()` / `obj.notify()` (inside `synchronized`) |
| `Interlocked.Increment` | `AtomicInteger.incrementAndGet` |
| `volatile` | `volatile` |
| `ConcurrentDictionary` | `ConcurrentHashMap` |
| `ManualResetEventSlim` | `CountDownLatch` / `CompletableFuture` |
| `Channel<T>` | `BlockingQueue<T>` / `LinkedBlockingQueue` |
| `Parallel.ForEach` | `parallelStream()` / `ExecutorService` |
| `IProgress<T>` | a `Consumer<T>` callback you call yourself |

---

## ✅ Same as C#

- Threads, locks, atomics, semaphores, and concurrent collections all exist with familiar semantics.
- A memory model (the JMM) defines visibility/ordering, like .NET's. `volatile` and locks establish happens-before.
- Deadlocks, races, and visibility bugs are exactly the same hazards.
- "Shared mutable state needs synchronization" is unchanged.

---

## 🔀 Key differences

### 1. The mental flip: blocking code on virtual threads, not `async`/`await`

In C#, scalable I/O requires coloring your code `async` and propagating `await` all the way
up. In Java 21+, you write **straight-line blocking code** and run it on a **virtual
thread**. When it blocks (I/O, `sleep`, lock), the JVM parks the continuation and frees the
underlying OS (carrier) thread to run other virtual threads.

```csharp
// C# — coloring spreads through the whole call chain
async Task<string> GetUserName(int id) {
    var user = await _db.FindAsync(id);
    var profile = await _http.GetAsync($"/p/{user.Pid}");
    return profile.Name;
}
```

```java
// Java — ordinary blocking calls; cheap because it's a virtual thread
String getUserName(int id) {
    var user = db.find(id);                 // blocks the virtual thread, not the OS thread
    var profile = http.get("/p/" + user.pid());
    return profile.name();
}

// run it
try (var exec = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> f = exec.submit(() -> getUserName(42));
    System.out.println(f.get());
}   // close() waits for all submitted tasks
```

You can spawn **millions** of virtual threads. There is no `async`/sync split and no
"sync-over-async deadlock" class of bugs.

### 2. `CompletableFuture` is the `Task` analog (combinator style)

When you *do* want explicit composition/continuations:

```csharp
// C#
Task<int> t = Task.Run(() => Compute());
var t2 = t.ContinueWith(x => x.Result * 2);
await Task.WhenAll(a, b);
```

```java
// Java
CompletableFuture<Integer> t = CompletableFuture.supplyAsync(this::compute, executor);
CompletableFuture<Integer> t2 = t.thenApply(x -> x * 2);          // ContinueWith
CompletableFuture<Integer> t3 = t.thenCompose(this::nextStageAsync); // like SelectMany/await flatten
CompletableFuture.allOf(a, b).join();                              // WhenAll
Object first = CompletableFuture.anyOf(a, b).join();              // WhenAny

t.exceptionally(ex -> fallback)      // catch
 .whenComplete((res, ex) -> cleanup());
```

`.get()` throws checked `ExecutionException`/`InterruptedException`; `.join()` throws an
unchecked `CompletionException`. With virtual threads, you often skip `CompletableFuture`
entirely and just block.

### 3. Cancellation = interruption (there is no `CancellationToken`)

```csharp
// C#
async Task Work(CancellationToken ct) {
    while (!ct.IsCancellationRequested) {
        ct.ThrowIfCancellationRequested();
        await Task.Delay(100, ct);
    }
}
```

```java
// Java — cooperative interruption
void work() throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        Thread.sleep(100);   // throws InterruptedException when interrupted
        // ... check Thread.interrupted() at cancellation points
    }
}
// to cancel:
Future<?> f = exec.submit(task);
f.cancel(true);   // sets the interrupt flag on the running thread
```

Key gotchas: blocking methods throw `InterruptedException` (a checked exception — see
[02-Fundamentals](02-Fundamentals.md)); catching it **clears** the interrupt flag, so you
should usually re-set it (`Thread.currentThread().interrupt()`) or propagate. There is no
unified token you thread through every call — interruption is per-thread state.

### 4. Locks, atomics, volatile

```java
// synchronized — intrinsic lock (like lock(obj))
private final Object mutex = new Object();
synchronized (mutex) { /* critical section */ }

// or synchronized methods (locks on 'this' / the Class object for static)
public synchronized void inc() { count++; }

// ReentrantLock — explicit, supports tryLock, fairness, multiple conditions
private final ReentrantLock lock = new ReentrantLock();
lock.lock();
try { /* ... */ } finally { lock.unlock(); }   // ALWAYS unlock in finally

// Atomics (like Interlocked)
AtomicInteger counter = new AtomicInteger();
counter.incrementAndGet();
counter.compareAndSet(expected, next);
LongAdder hot = new LongAdder();   // better than AtomicLong under high contention

// volatile — visibility + ordering (no atomicity for compound ops)
private volatile boolean running = true;
```

`synchronized` is reentrant and auto-releases on scope exit/exception (no `finally`
needed); `ReentrantLock` gives you `tryLock`, timeouts, and `Condition`s but you must
`unlock()` in `finally`.

### 5. Coordination primitives

```java
CountDownLatch ready = new CountDownLatch(3);   // wait for N events (one-shot)
ready.countDown();  ready.await();

Semaphore permits = new Semaphore(5);           // like SemaphoreSlim
permits.acquire(); try { ... } finally { permits.release(); }

BlockingQueue<Task> queue = new LinkedBlockingQueue<>();  // producer/consumer (≈ Channel<T>)
queue.put(task);          // blocks if full
Task t = queue.take();    // blocks if empty

CyclicBarrier barrier = new CyclicBarrier(parties);       // reusable rendezvous
```

### 6. Structured concurrency (Java 25)

The modern, recommended way to run subtasks as a unit — if one fails, the rest are
cancelled, and the scope won't leak threads:

```java
try (var scope = StructuredTaskScope.open()) {   // Java 25 finalized API
    var user    = scope.fork(() -> findUser(id));
    var profile = scope.fork(() -> fetchProfile(id));
    scope.join();                                 // wait for both
    return new Page(user.get(), profile.get());
}   // on exit, everything is joined or cancelled — no orphan threads
```

This is the closest thing to "`await Task.WhenAll` with proper cancellation and scoping,"
and it's the idiom to prefer for fan-out/fan-in over raw `CompletableFuture.allOf`.

---

## 🪤 Traps for C# developers

- **There is no `await`.** Don't search for it — block on a virtual thread instead. Forgetting this leads to writing awkward `CompletableFuture` chains everywhere.
- **`InterruptedException` is checked** — every blocking call (`sleep`, `take`, `await`, `get`) forces you to handle it; swallowing it clears the interrupt flag (re-assert it).
- **`Future.get()` blocks** — calling it on the same thread that should do other work serializes you (the classic `.Result` deadlock analog, minus the SynchronizationContext nuance).
- **`synchronized` pins virtual threads** to their carrier in older builds — prefer `ReentrantLock` inside virtual threads if you hold a lock across blocking I/O (largely resolved in Java 24+, but know it).
- **Don't pool virtual threads** — they're cheap; use `newVirtualThreadPerTaskExecutor()`, not a fixed pool. Pool only platform threads or scarce resources.
- **`parallelStream()` uses the shared common pool** — blocking work inside starves everything; use a dedicated executor or virtual threads.
- **`volatile` doesn't make `count++` atomic** — that's read-modify-write; use `AtomicInteger`.
- **No `ConfigureAwait`/SynchronizationContext** — there's no UI-thread-marshaling concept on the server; Swing/JavaFX have their own EDT/Application thread.
- **`HashMap` is not thread-safe** (like `Dictionary`); use `ConcurrentHashMap`.
- **Double-checked locking needs `volatile`** on the field (same as the C# subtlety).

---

## 🎯 Idiom shift

- Default to **write blocking code, run on virtual threads** (`Executors.newVirtualThreadPerTaskExecutor()`); reach for `CompletableFuture` only for explicit pipelines.
- Use **`StructuredTaskScope`** for fan-out/fan-in instead of manually joining futures.
- Model cancellation as **interruption**; always handle/propagate `InterruptedException`.
- Prefer **`ReentrantLock` + `finally`** or `synchronized`; use `Atomic*`/`LongAdder` for counters.
- Use **`BlockingQueue`** where you'd use a `Channel<T>`.

→ Next: [10-MemoryPerformance.md](10-MemoryPerformance.md)
