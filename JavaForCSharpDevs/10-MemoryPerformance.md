# 10 — Memory & Performance

> Maps to C# [09-MemoryPerformance](../09-MemoryPerformance/README.md). Same managed-GC story, but **no value types, no `Span`/`stackalloc`, and no `IDisposable`** — Java uses **try-with-resources**.

---

## ⚡ TL;DR

1. **Everything (except primitives) is a heap object.** No `struct`, no `ref struct`, no stack-allocated composites — so you can't lay out data the way C# lets you. (Project Valhalla will add value types *later*.)
2. **No `Span<T>`/`Memory<T>`/`stackalloc`.** For zero-copy/native buffers you use `ByteBuffer` or the Foreign Function & Memory API's `MemorySegment` (see [15-InteropNative](15-InteropNative.md)).
3. **`IDisposable`/`using` → `AutoCloseable` + try-with-resources.** Deterministic cleanup exists, just with different syntax. There is no `~Finalizer` you should rely on — use `Cleaner`/`AutoCloseable`.
4. **Pluggable GCs:** G1 (default), **ZGC** and **Shenandoah** (sub-millisecond pauses), Parallel, Serial, Epsilon. You *choose* one with a flag.
5. **Benchmark with JMH**, not a stopwatch — the JIT (C2) warms up, so naive timing lies.

---

## C# → Java mapping

| C# | Java |
|---|---|
| `struct` (stack/inline) | *(none)* — all objects on heap (Valhalla future) |
| `ref struct` / `Span<T>` | *(none)* — `ByteBuffer`, `MemorySegment`, arrays + offsets |
| `stackalloc` | *(none)* — `MemorySegment.ofArray` / allocate off-heap |
| `IDisposable` / `Dispose()` | `AutoCloseable` / `close()` |
| `using (var x = ...)` | `try (var x = ...) { }` (try-with-resources) |
| `~Finalizer()` | `finalize()` (deprecated) → `java.lang.ref.Cleaner` |
| `GC.Collect()` | `System.gc()` (a *hint*, usually ignored/avoided) |
| `WeakReference<T>` | `WeakReference<T>` / `SoftReference` / `PhantomReference` |
| `ArrayPool<T>` | hand-rolled pools / `ByteBuffer` reuse / Netty pools |
| `GCHandle` / `fixed` | FFM API (`Arena`, `MemorySegment`) |
| Gen0/1/2 + LOH | young/old generations (region-based in G1) |
| `<ServerGarbageCollection>` | `-XX:+UseG1GC` / `-XX:+UseZGC` etc. |
| `MemoryMarshal` / `Unsafe` | `sun.misc.Unsafe` (legacy) / FFM API |

---

## ✅ Same as C#

- Generational, tracing garbage collection with automatic memory management.
- Tiered JIT compilation: interpret → C1 → C2 (like .NET's tiered JIT/quick-jit).
- Escape analysis can stack-allocate or scalar-replace short-lived objects.
- Memory leaks still happen via lingering references (static collections, listeners, caches) — the GC only collects unreachable objects.
- `string` interning, immutable strings, `StringBuilder` for concatenation in loops.

---

## 🔀 Key differences

### 1. No value types — layout and allocation are not yours to control

```csharp
// C# — struct lives inline; array of structs is one contiguous block, no per-element heap object
struct Point { public int X, Y; }
Point[] pts = new Point[1000];   // 1000 * 8 bytes, contiguous, zero GC pressure per element
```

```java
// Java — every Point is a separate heap object; the array holds references
record Point(int x, int y) {}
Point[] pts = new Point[1000];   // 1000 references + 1000 heap objects (or all null until filled)
```

To get contiguous numeric data in Java you use **parallel primitive arrays** (`int[] xs, ys`)
or pack into a single `int[]`/`long[]`/`ByteBuffer`. This is the main perf adjustment for
data-heavy code. (Project Valhalla's *value classes* will eventually close this gap, but
don't count on them yet.)

### 2. Deterministic cleanup: `AutoCloseable` + try-with-resources

```csharp
// C#
using var file = new StreamReader("data.txt");
var line = file.ReadLine();
// disposed at end of scope
```

```java
// Java — resource is closed automatically, even on exception, in reverse order
try (var reader = Files.newBufferedReader(Path.of("data.txt"));
     var writer = Files.newBufferedWriter(Path.of("out.txt"))) {
    writer.write(reader.readLine());
}   // writer.close() then reader.close() called here
```

Implement `AutoCloseable` (one method, `close()`) to make your own type usable in
try-with-resources — the analog of implementing `IDisposable`.

### 3. Finalizers are dead — use `Cleaner`

`Object.finalize()` is deprecated for removal and unreliable (no guaranteed timing). Don't
use it. For native-resource cleanup as a safety net behind `AutoCloseable`, use `Cleaner`:

```java
private static final Cleaner CLEANER = Cleaner.create();
// register a cleanup action tied to an object's reachability
CLEANER.register(this, () -> freeNativeHandle(handle));
```

The primary cleanup path should always be explicit `close()` via try-with-resources;
`Cleaner` is the fallback (like a finalizer behind `Dispose`, but without resurrection risk).

### 4. Choose your garbage collector

Unlike .NET's "workstation vs server" toggle, Java ships several full GCs you select by flag:

| GC | Flag | Use when |
|---|---|---|
| **G1** (default) | `-XX:+UseG1GC` | Balanced; good default for servers |
| **ZGC** | `-XX:+UseZGC` | Large heaps, need sub-millisecond pauses |
| **Shenandoah** | `-XX:+UseShenandoahGC` | Low pause, concurrent compaction |
| **Parallel** | `-XX:+UseParallelGC` | Throughput batch jobs, pauses OK |
| **Serial** | `-XX:+UseSerialGC` | Tiny heaps / single core / containers |
| **Epsilon** | `-XX:+UseEpsilonGC` | No-op GC for benchmarking/short-lived |

Heap sizing: `-Xms` (initial) / `-Xmx` (max) replace .NET's mostly-automatic sizing. In
containers, the JVM is container-aware and uses `-XX:MaxRAMPercentage`.

### 5. Off-heap / zero-copy without `Span`

```java
// Direct (off-heap) buffer — like a pinned native buffer
ByteBuffer buf = ByteBuffer.allocateDirect(1024);

// Foreign Function & Memory API (Java 22+) — the modern Span/Unsafe replacement
try (Arena arena = Arena.ofConfined()) {
    MemorySegment seg = arena.allocate(1024);
    seg.set(ValueLayout.JAVA_INT, 0, 42);
}   // memory freed deterministically on arena close
```

`MemorySegment` + `Arena` give bounds-checked, deterministically-freed native memory —
covering many `Span<T>`/`stackalloc`/`Marshal` use cases. (See [15-InteropNative](15-InteropNative.md).)

### 6. Object headers and sizing

Every Java object carries a header (mark word + class pointer, ~12–16 bytes) plus padding to
8-byte alignment. Combined with "no value types," small wrappers are relatively expensive —
`List<Integer>` of a million ints is far heavier than `int[]` (boxing + headers + references).
This is the same boxing concern from [05-Generics](05-Generics.md), now from the perf angle.

---

## 🪤 Traps for C# developers

- **No `struct`** — you can't avoid heap allocation for composites; restructure hot data into primitive arrays.
- **Boxing in generic collections** (`List<Integer>`) is silent and costly — use `int[]`/`IntStream` in hot paths.
- **Don't call `System.gc()`** — it's a hint and usually a smell; tune GC flags instead.
- **`finalize()` is a trap** — never rely on it; use `AutoCloseable`/`Cleaner`.
- **try-with-resources only closes what it declares** — a resource created *inside* the body isn't auto-closed.
- **Leaks via statics/listeners/`ThreadLocal`** — same as C#; `ThreadLocal` on a pooled thread that's never removed is a classic.
- **Micro-benchmarking without JMH** gives garbage numbers — the C2 JIT needs thousands of iterations to warm up; dead-code elimination can delete your benchmark.
- **`-Xmx` too low → `OutOfMemoryError`**; there's no automatic "grow forever." Size it.
- **String concatenation in loops** allocates — use `StringBuilder` (same as C#, but worth repeating).

---

## 🎯 Idiom shift

- Stop thinking in `struct` layouts; for performance, think **primitive arrays / packed buffers**.
- Wrap every resource in **try-with-resources**; implement `AutoCloseable`, not a finalizer.
- Pick and tune a **GC by flag** (ZGC for latency-sensitive services) and set `-Xmx` deliberately.
- Use **JMH** for any performance claim.
- For native/zero-copy work, learn the **FFM API (`Arena`/`MemorySegment`)** instead of looking for `Span`.

→ Next: [11-AdvancedLanguage.md](11-AdvancedLanguage.md)
