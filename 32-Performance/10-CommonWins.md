# Common Wins — The Usual Suspects

## What it is

After profiling enough .NET apps, the same culprits recur. This file catalogs the **usual suspects** — high-frequency, high-impact problems you'll find again and again — so that once a profiler ([04-DotnetTrace.md](04-DotnetTrace.md), [05-DotnetDump.md](05-DotnetDump.md)) points you at a hot spot, you recognize the pattern and know the fix. **Still measure first** ([01-Mindset.md](01-Mindset.md)) — but these are where the wins usually are. They cluster into a few themes: **allocations/GC pressure**, **database access**, **async misuse**, and **doing avoidable work**.

## Why it exists

Most .NET performance problems in real systems are **not exotic**. The same handful of causes show up again and again: allocation churn, database round trips, async misuse, missing caching, and work that doesn't need doing. Knowing these patterns tells you where to look first after profiling, and which fixes usually pay off most. It's not a substitute for measurement, just a prioritized checklist for what the profile shows.

---

## 1. Excessive allocations (GC pressure)

The #1 .NET performance issue is **too many allocations** in hot paths, which drive GC ([Ch09 §02](../09-MemoryPerformance/02-GarbageCollection.md)) — visible as high allocation rate / frequent Gen2 in counters ([03-DotnetCounters.md](03-DotnetCounters.md)). Common offenders and fixes:

- **String concatenation in loops** — `s += x` is O(n²) allocations. Use **`StringBuilder`** or `string.Join` ([Ch01 §03](../01-Fundamentals/03-StringsAndChars.md)).
- **LINQ in hot loops** — each `Where`/`Select` allocates iterators/closures; in a tight hot path, a plain loop avoids them ([Ch06](../06-LINQ/README.md)).
- **Boxing** value types (e.g., into `object`/non-generic APIs) — allocates; use generics ([Ch03](../03-TypeSystem/README.md)).
- **Unnecessary intermediate collections** — `.ToList()` then iterate; stream instead.
- **Large/repeated buffers** — reuse via **`ArrayPool<T>`**, and use **`Span<T>`/`Memory<T>`** to slice without copying ([Ch09](../09-MemoryPerformance/README.md)).

The fix theme: **allocate less** on hot paths — `Span`, pooling, `StringBuilder`, avoiding LINQ/boxing where it's hot. Allocation profiling ([04-DotnetTrace.md](04-DotnetTrace.md)) finds the worst offenders.

---

## 2. Database: N+1 and over-fetching

Data access is the most common *whole-app* bottleneck (and often dwarfs CPU micro-optimizations):

- **N+1 queries** — iterating entities and lazily loading a relation per item → 1 + N queries instead of 1. Fix with **eager loading** (`Include`) or a projection ([Ch19 §02](../19-EFCore/02-Querying.md)). The **VS Database profiler** ([07-VisualStudioProfiler.md](07-VisualStudioProfiler.md)) exposes this instantly (a flood of identical small queries).
- **Over-fetching** — `SELECT *`/loading whole entities when you need two columns. **Project** to a DTO (`Select`) so the DB returns only what's needed ([Ch19 §09](../19-EFCore/09-Performance.md)).
- **Missing `AsNoTracking`** — read-only queries pay change-tracking overhead; add `AsNoTracking()` for reads ([Ch19 §03](../19-EFCore/03-ChangeTracking.md)).
- **Missing indexes** — a slow query is often a missing index, not slow code. Check the query plan.
- **Chatty round-trips** — many small queries; batch or restructure.

Database wins usually beat CPU micro-tuning by orders of magnitude — profile the **Database** dimension early for data apps.

---

## 3. Async misuse

- **Sync-over-async** — `.Result` / `.Wait()` / `.GetAwaiter().GetResult()` blocks a thread waiting on async work, causing **thread-pool starvation** under load (growing thread count + queue in counters — [03-DotnetCounters.md](03-DotnetCounters.md); blocked threads in a dump — [05-DotnetDump.md](05-DotnetDump.md)). Fix: **async all the way** — `await` instead of blocking ([Ch08](../08-Concurrency/README.md)).
- **Not using async for I/O** — synchronous I/O ties up threads. Use the async APIs ([Ch15 §01](../15-IO/01-FileSystem.md)).
- **Async over trivial sync work** — wrapping CPU-trivial work in `Task.Run` adds overhead without benefit.
- **Missing `CancellationToken` flow** — work continues after the caller gave up, wasting resources ([Ch17 §01](../17-HostingDIConfig/01-GenericHost.md)).

Thread-pool starvation from sync-over-async is one of the most common "the app is mysteriously slow/unresponsive under load" causes.

---

## 4. Caching what you recompute / refetch

Repeatedly computing or fetching the same thing is wasted work. Add a cache at the right layer ([Ch20](../20-DataAndCaching/README.md)):

- **In-memory cache** (`IMemoryCache`) for hot, per-instance data; **distributed/HybridCache** for shared/scaled data (with stampede protection — [Ch20 §05](../20-DataAndCaching/05-HybridCache.md)).
- **Output caching** for whole responses ([Ch20 §06](../20-DataAndCaching/06-OutputCaching.md)).
- **Memoize** expensive pure computations.

But cache deliberately — wrong invalidation causes stale-data bugs. Cache the things profiling shows are recomputed/refetched hot.

---

## 5. Doing avoidable work

- **Reflection in hot paths** — cache `MethodInfo`/`PropertyInfo` or use source generators ([Ch13 / Ch13](../13-Reflection/README.md)); reflection per call is slow.
- **Logging too much / expensive log args** — string-interpolating log messages that are filtered out, or logging in tight loops. Use structured logging with level checks ([Ch26 §02](../26-Observability/02-ILogger.md)).
- **Serializing more than needed** / reflection-based serialization in hot paths — use System.Text.Json **source generation** ([Ch15 §05](../15-IO/05-SystemTextJson.md)).
- **Exceptions for control flow** — throwing/catching is expensive (high exception count in counters — [03-DotnetCounters.md](03-DotnetCounters.md)); use `Try...` patterns / result types for expected cases ([Ch36](../36-BestPractices/README.md)).
- **Regex compiled per call** — use a source-generated/compiled, cached `Regex`.

---

## The recurring themes

```
Allocate less    → Span/Memory, ArrayPool, StringBuilder, avoid LINQ/boxing on hot paths
Touch the DB less→ fix N+1 (Include/project), AsNoTracking, index, batch
Don't block      → async all the way; no .Result/.Wait()
Don't repeat     → cache recomputed/refetched results
Don't do junk    → cache reflection, gate logging, source-gen serialization, no exceptions-as-flow
```

Most real-world .NET performance wins come from these five themes — but **which** one applies is what profiling tells you. Recognize the pattern at the hot spot, apply the matching fix, **re-measure** ([01-Mindset.md](01-Mindset.md)).

---

## 6. Serialization and string handling

- Use **System.Text.Json source generation** (`JsonSerializerContext`) on hot API paths. It skips reflection-based metadata building, starts faster, and allocates less ([15-IO/05-SystemTextJson.md](../15-IO/05-SystemTextJson.md)).
- **Reuse `JsonSerializerOptions`**. A new instance per call rebuilds its metadata cache, a classic 10×-slower bug.
- Stream large payloads (`SerializeAsync` to the response stream, `DeserializeAsyncEnumerable`) instead of building giant strings.
- Avoid string concatenation in loops, use `StringBuilder`/`string.Create`, and use `StringComparison.Ordinal` for non-linguistic comparisons ([01-Fundamentals/03-StringsAndChars.md](../01-Fundamentals/03-StringsAndChars.md)).

## 7. Collections and lookups

- Use `Dictionary`/`HashSet` instead of `List.Contains`/`First(x => ...)` in loops. O(n²) hides easily in innocent-looking code.
- **Presize** collections when the count is known (`new List<T>(n)`, `[with(capacity: n), ..]` in C# 15).
- Freeze read-mostly lookup tables (`FrozenDictionary`, .NET 8+) built once at startup ([07-Collections/10-FrozenCollections.md](../07-Collections/10-FrozenCollections.md)).

## 8. Logging and diagnostics overhead

- Use message templates or `[LoggerMessage]` source-generated logging, never interpolated strings, so disabled levels cost nothing ([17-HostingDIConfig/14-LoggingPrimer.md](../17-HostingDIConfig/14-LoggingPrimer.md)).
- Don't log full request/response bodies on hot paths.
- **Exceptions are expensive**. Don't use them for control flow (`int.TryParse`, not `try { int.Parse }`). A high exception rate in `dotnet-counters` is a red flag.

## 9. HTTP clients and connections

- Use **`IHttpClientFactory`** or a long-lived `HttpClient`. A `new HttpClient()` per request exhausts sockets and repeats DNS and TLS work ([21-NetworkingHttp/03-IHttpClientFactory.md](../21-NetworkingHttp/03-IHttpClientFactory.md)).
- Enable response compression, HTTP/2 multiplexing, and connection pooling defaults. Avoid synchronous `HttpClient` calls.

## 10. Platform defaults you get for free

- **Upgrade the runtime.** Each .NET release brings JIT, GC and BCL improvements: .NET 10's escape analysis and devirtualization, .NET 11's further JIT work ([11-ModernFeatures/08-DotNet10Runtime.md](../11-ModernFeatures/08-DotNet10Runtime.md)).
- Server GC with **DATAS** suits services. **ReadyToRun** or **Native AOT** improves startup ([34-Deployment](../34-Deployment/README.md)).
- **Output caching** and **HybridCache** remove whole classes of repeated work ([20-DataAndCaching](../20-DataAndCaching/README.md)).

---

## Common bugs
### Fixing a "usual suspect" that isn't the bottleneck

These are *likely* culprits, not *certain* ones. Optimizing string concat when the bottleneck is an N+1 query wastes effort. **Profile first**; match the fix to the proven hot spot.

### Micro-optimizing allocations while ignoring the DB

A data app's bottleneck is usually database access (N+1/over-fetch), which dwarfs allocation micro-tuning. Check the DB dimension before micro-optimizing CPU/allocations.

### "Async everywhere" without understanding

Async helps **I/O** (frees threads); wrapping trivial CPU work in `Task.Run` adds overhead. And the real killer is **sync-over-async** (`.Result`) — fix blocking, don't cargo-cult async.

### Over-caching

Caching everything causes stale-data bugs and memory growth. Cache what's *proven* hot, with correct invalidation/expiry ([Ch20](../20-DataAndCaching/README.md)).

### Re-measuring skipped

After applying a fix, **re-measure** to confirm it helped (and didn't regress). An "optimization" that doesn't move the metric should be reverted ([01-Mindset.md](01-Mindset.md)).

---

## Performance notes

Rough order of impact in typical web services: **database round trips and query shape** ≫ **network calls without caching** > **allocation churn and serialization** > **CPU-bound algorithmic issues** > micro-optimizations. Measure your own system, because this ranking is a heuristic, not a rule.

## When to use / when to avoid

- **Use** this list *after* profiling, to recognize what a hot spot is and pick a fix.
- **Avoid** applying it blindly. Rewriting code that isn't on a hot path adds complexity with no benefit ([01-Mindset.md](01-Mindset.md)).

---

## Summary

- The recurring .NET bottlenecks cluster into five themes: **excessive allocations** (GC pressure — fix with `Span`/`ArrayPool`/`StringBuilder`, avoid LINQ/boxing on hot paths), **database** (N+1/over-fetch — `Include`/project/`AsNoTracking`/index — often the biggest win), **async misuse** (**sync-over-async** → thread-pool starvation — go async all the way), **missing caching** (cache recomputed/refetched results — [Ch20](../20-DataAndCaching/README.md)), and **avoidable work** (reflection, over-logging, exceptions-as-flow, reflection serialization).
- These are **likely** suspects to recognize once profiling points at a hot spot — **not** an excuse to skip measuring ([01-Mindset.md](01-Mindset.md)).
- For **data apps**, check the **database** dimension first (N+1 via the VS Database profiler — [07](07-VisualStudioProfiler.md)) — it usually dwarfs CPU/allocation micro-tuning.
- Apply the fix matching the proven bottleneck, then **re-measure** to confirm the win.

→ Next: [Questions.md](Questions.md)
