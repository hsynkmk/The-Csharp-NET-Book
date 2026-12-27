# Performance Mindset

## What it is

The single most important rule of performance work: **measure, don't guess.** Developers' intuition about *where* a program spends its time is famously, reliably wrong — the bottleneck is almost never where you think. Optimizing based on a hunch wastes effort on code that doesn't matter (and often makes it more complex and buggier) while the real hot path goes untouched. The discipline is: **profile first** to find the actual bottleneck, optimize *that*, then **measure again** to confirm the change helped. Everything in this chapter — BenchmarkDotNet ([02-BenchmarkDotNet.md](02-BenchmarkDotNet.md)), the `dotnet-*` tools ([03](03-DotnetCounters.md)–[05](05-DotnetDump.md)), profilers ([06](06-PerfView.md)–[08](08-JetBrainsTools.md)) — exists to replace guessing with data.

> The memory/performance *mechanics* (GC, allocations, Span, value vs reference) are in [Ch09](../09-MemoryPerformance/README.md). This chapter is about the *methodology and tooling* to find and fix problems in real .NET apps.

---

## Why intuition fails

Several biases make guessing unreliable:

- **The bottleneck is concentrated** — by Amdahl's law and the typical 90/10 rule, a tiny fraction of code dominates runtime. You can't eyeball which 10% it is.
- **Modern hardware/runtime is non-intuitive** — caching, branch prediction, JIT optimization ([Ch12 §02](../12-Runtime/02-JIT.md)), and GC ([Ch09 §02](../09-MemoryPerformance/02-GarbageCollection.md)) mean "obviously slow" code may be fast and vice versa.
- **Micro-optimizations mislead** — shaving cycles off a function called rarely is pointless; the win is in the hot path or in *allocations* driving GC pressure.
- **Confirmation bias** — once you suspect a culprit, you "find" evidence for it. A profiler is impartial.

So the first move on any perf problem is **not** to start editing code — it's to **attach a profiler / run a benchmark** and let the data point you at the real hot spot.

---

## The methodology

A disciplined performance workflow:

1. **Define the goal** — what metric matters? Latency (p50/p95/p99), throughput (req/s), memory footprint, startup time, allocation rate? Optimize for the *right* metric (p99 latency ≠ average).
2. **Establish a baseline** — measure current performance under **realistic** conditions/data. You can't tell if you improved without a before number.
3. **Profile to find the bottleneck**: use the right tool (see *Choosing the right tool* below) to locate where time and memory actually go.
4. **Form a hypothesis and change *one* thing** — targeted at the proven bottleneck.
5. **Measure again** — confirm the change helped (and didn't regress elsewhere). Keep it only if it did.
6. **Repeat or stop** — when you've hit the goal, **stop** (further optimization adds complexity for diminishing returns).

The loop is **baseline → profile → fix → re-measure**. Skipping the measurement steps is how teams "optimize" their way into slower, more complex code.

---

## Choosing the right tool

Different problems need different tools (detailed in the rest of the chapter):

| You want to know | Tool |
|---|---|
| Is this *small* code path faster than that one? | **BenchmarkDotNet** ([02](02-BenchmarkDotNet.md)) — microbenchmarks |
| What's happening in a *live* process right now (GC, CPU, thread pool)? | **dotnet-counters** ([03](03-DotnetCounters.md)) |
| Where does CPU time / allocation go (sampled)? | **dotnet-trace** ([04](04-DotnetTrace.md)), profilers ([06](06-PerfView.md)–[08](08-JetBrainsTools.md)) |
| What's on the heap / why isn't it collected (a leak)? | **dotnet-dump** ([05](05-DotnetDump.md)), dotMemory ([08](08-JetBrainsTools.md)) |
| Deep CLR/ETW analysis (Windows) | **PerfView** ([06](06-PerfView.md)) |

Match the tool to the question: a **microbenchmark** for "which implementation is faster," **live counters** for "what's my running app doing," a **trace** for "where's the CPU going," a **dump** for "why is memory growing."

---

## A practical profiling workflow

Applied to a real performance problem, the loop looks like this:

1. **Reproduce** the problem with a representative workload, such as a load test or a replayed traffic sample.
2. **Triage with `dotnet-counters`** ([03](03-DotnetCounters.md)). Is it CPU-bound? GC-heavy (`dotnet.gc.pause.time`, `dotnet.gc.heap.total_allocated`)? Thread-pool starvation (`threadpool-queue-length` climbing)? An exception storm (`exception-count`)?
3. **CPU-bound**: take a CPU trace with `dotnet-trace`, PerfView or the VS profiler. Read the hot stacks and optimize the actual hot path.
4. **Allocation- or GC-heavy**: use an allocation profiler (VS .NET Object Allocation, dotMemory, or PerfView *GC Heap Alloc Stacks*). Reduce allocations with pooling, `Span<T>`, structs, and by avoiding LINQ and closures in hot loops.
5. **Memory keeps growing**: take two heap snapshots over time (`dotnet-gcdump` or `dotnet-dump`), diff them, and follow `gcroot` to the leak ([05](05-DotnetDump.md)).
6. **Verify the fix** for a specific method with a BenchmarkDotNet micro-benchmark ([02](02-BenchmarkDotNet.md)).
7. **Re-measure the whole app**. A local win can be globally irrelevant.

---

## Reading allocation data

The allocation culprits profilers reveal most often:

| Culprit | Typical fix |
|---|---|
| **Boxing**: value types passed as `object` or through non-generic interfaces | generics, `IEquatable<T>`, avoid `object` APIs ([03-TypeSystem/07-BoxingUnboxing.md](../03-TypeSystem/07-BoxingUnboxing.md)) |
| **LINQ in hot paths**: iterators, closures, delegates | plain loops, or cached delegates |
| **String concatenation in loops** | `StringBuilder`, `string.Create`, interpolated string handlers |
| **Async state machines** that complete asynchronously | `ValueTask` for hot, often-synchronous paths ([08-Concurrency/04-ValueTask.md](../08-Concurrency/04-ValueTask.md)) |
| **Large temporary arrays** (≥ 85,000 bytes go to the LOH) | `ArrayPool<T>.Shared` ([09-MemoryPerformance/07-ArrayPool.md](../09-MemoryPerformance/07-ArrayPool.md)) |
| **Small temporary buffers** | `stackalloc` + `Span<T>` |

The full toolbox is `Span<T>`/`Memory<T>`, `ArrayPool<T>`, `stackalloc`, `struct`/`readonly struct`, source generators (no reflection), and caching. See [Chapter 09](../09-MemoryPerformance/README.md) and [10-CommonWins.md](10-CommonWins.md).

---

## Premature optimization (and its opposite)

Knuth's "premature optimization is the root of all evil" is widely quoted — and widely misused. The real point: **don't optimize *speculatively*, before measuring**, sacrificing clarity for unproven gains. It does **not** mean "ignore performance":

- **Architecture/algorithm choices** matter up front — an O(n²) algorithm or an N+1 query ([Ch19 §02](../19-EFCore/02-Querying.md)) won't be saved by micro-tuning later. Choose sound algorithms and data structures from the start.
- **Micro-optimizations** (caching a `MethodInfo`, avoiding an allocation) should wait for **profiling evidence**.

So: get the **big-picture** design and complexity right early (that's not premature), but defer **low-level tuning** until a profiler proves it's needed. The opposite failure — ignoring performance entirely until it's a crisis — is just as costly.

---

## Realistic measurement conditions

Measurements only matter if they reflect reality:

- **Release builds, not Debug** — Debug disables optimizations ([02-BenchmarkDotNet.md](02-BenchmarkDotNet.md)).
- **Representative data/load** — profiling with 10 rows when production has 10 million tells you nothing about the real hot path.
- **Production-like environment** — your fast dev machine isn't a constrained container; profile where it matters ([Ch28 §10](../28-MAUI/10-Performance.md) makes the same point for devices).
- **Warm state** — account for JIT warmup ([Ch12 §02](../12-Runtime/02-JIT.md)) and cold caches; measure steady-state unless startup *is* the concern.

---

## Common bugs
### Optimizing without measuring

Editing code based on a hunch wastes effort on the wrong place and adds complexity/bugs. Always **profile first**, then optimize the proven bottleneck.

### No baseline

Without a before-measurement you can't prove an "optimization" helped (or that it regressed something). Establish a baseline first; re-measure after.

### Optimizing the wrong metric

Tuning average latency when p99 is the SLA, or CPU when allocations are the problem, misses the goal. Define and measure the metric that actually matters.

### Unrealistic test conditions

Profiling Debug builds, tiny data, or a fast dev box gives misleading results. Measure Release, realistic data, production-like environment, warm state.

### Observer effect

Heavy profilers, especially instrumenting or tracing modes, slow the program and can distort *relative* timings. Prefer low-overhead sampling (`dotnet-counters`, `dotnet-trace` CPU sampling) in production, and keep heavy instrumentation for development.

### Watching averages instead of tails

High average throughput can hide long GC pauses or lock waits that wreck p99 latency. For services, watch `dotnet.gc.pause.time`, single pause durations, and latency **percentiles**, not just means.

### Never stopping

Endless optimization adds complexity for diminishing returns. Set a goal; when you hit it, **stop**.

---

## Summary

- **Measure, don't guess** — intuition about bottlenecks is reliably wrong (the hot path is concentrated and non-intuitive); **profile first**, optimize the proven bottleneck, **re-measure** to confirm.
- Follow the methodology: **define the goal/metric → baseline → profile → change one thing → re-measure → stop when the goal is met** (the mechanics are in [Ch09](../09-MemoryPerformance/README.md); this chapter is the tooling).
- **Match the tool to the question**: BenchmarkDotNet (micro comparisons), dotnet-counters (live process), dotnet-trace/profilers (CPU/alloc hot spots), dotnet-dump/dotMemory (heap/leaks), PerfView (deep CLR/ETW).
- "**Premature optimization**" means avoid *speculative* micro-tuning before measuring — **not** ignoring performance: get **algorithms/architecture** right early, defer **micro-optimizations** to profiling evidence.
- Measure under **realistic conditions** (Release, representative data/load, production-like environment, warm state) or the numbers mislead.

→ Next: [02-BenchmarkDotNet.md](02-BenchmarkDotNet.md)
