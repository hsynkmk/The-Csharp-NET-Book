# BenchmarkDotNet

## What it is

BenchmarkDotNet is the standard .NET library for **rigorous micro-benchmarks**: the tool for the question *"is implementation A faster, or lower-allocating, than B?"* You use it to compare alternatives, validate an optimization, or catch a micro-level regression. To find *where* a whole application spends its time you **profile** instead ([04-DotnetTrace.md](04-DotnetTrace.md)). Naively timing code with `Stopwatch` gives misleading numbers (JIT warmup, GC, CPU scaling, dead-code elimination). BenchmarkDotNet handles all of that — warmup, multiple iterations, statistical analysis, and outlier detection — and reports trustworthy results with allocations.

```csharp
using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;

[MemoryDiagnoser]
public class StringBenchmarks {
    private readonly int[] _data = Enumerable.Range(0, 100).ToArray();

    [Benchmark(Baseline = true)]
    public string Concatenation() {
        string r = "";
        foreach (var n in _data) r += n;
        return r;
    }

    [Benchmark]
    public string StringBuilder() {
        var sb = new System.Text.StringBuilder();
        foreach (var n in _data) sb.Append(n);
        return sb.ToString();
    }
}

// Program.cs
BenchmarkRunner.Run<StringBenchmarks>();
```

```bash
dotnet run -c Release    # MUST be Release
```

---

## Why not just use Stopwatch?

```csharp
// ✗ — naive timing is wrong
var sw = Stopwatch.StartNew();
DoWork();
sw.Stop();
Console.WriteLine(sw.ElapsedMilliseconds);
```

Problems:
- **JIT warmup** — the first calls run unoptimized (Tier 0) then get re-JIT'd (Tier 1). You'd measure compilation, not steady-state.
- **GC interference** — a collection mid-measurement skews results.
- **Dead-code elimination** — the JIT may delete work whose result is unused.
- **No statistics** — one run is noise; you need many + variance analysis.
- **CPU frequency scaling** — turbo/throttling distorts short measurements.

BenchmarkDotNet warms up, runs many iterations across multiple processes, discards outliers, reports mean/median/stddev, and prevents dead-code elimination.

---

## Key attributes

```csharp
[MemoryDiagnoser]                    // report allocations + GC counts per op
[Benchmark]                          // mark a method as a benchmark
[Benchmark(Baseline = true)]         // the reference for relative comparison
[Params(10, 100, 1000)]              // run for each value of a field
[GlobalSetup]                        // run once before all benchmarks (not measured)
[GlobalCleanup]                      // run once after
[IterationSetup]                     // before each iteration (use sparingly)
[Arguments(1, 2)]                    // pass specific args to a benchmark method
```

### `[Params]` — measure across input sizes

```csharp
public class SortBench {
    [Params(100, 10_000, 1_000_000)]
    public int N;

    private int[] _data = null!;

    [GlobalSetup]
    public void Setup() => _data = Enumerable.Range(0, N)
        .Select(_ => Random.Shared.Next()).ToArray();

    [Benchmark]
    public int[] ArraySort() {
        var copy = (int[])_data.Clone();
        Array.Sort(copy);
        return copy;
    }
}
```

This produces a result row for each `N` — revealing how performance scales (O(n log n) etc.).

---

## Reading the output

```
| Method        | N      | Mean       | Error    | StdDev   | Ratio | Gen0   | Allocated |
|-------------- |------- |-----------:|---------:|---------:|------:|-------:|----------:|
| Concatenation | 100    | 1,234.5 ns | 12.3 ns  | 11.5 ns  | 1.00  | 2.5000 |   10480 B |
| StringBuilder | 100    |   234.5 ns |  2.3 ns  |  2.1 ns  | 0.19  | 0.1000 |     456 B |
```

| Column | Meaning |
|---|---|
| **Mean** | Average time per operation |
| **Error** | Half of the 99.9% confidence interval |
| **StdDev** | Standard deviation across runs |
| **Ratio** | Relative to the `Baseline` (0.19 = 5× faster) |
| **Gen0/1/2** | GC collections per 1000 ops |
| **Allocated** | Bytes allocated per op (`[MemoryDiagnoser]`) |

Focus on **Mean** (and its Error — overlapping intervals mean "no significant difference") and **Allocated** (often the real story — fewer allocations = less GC pressure). The Ratio makes comparisons obvious.

---

## Preventing dead-code elimination

The JIT removes computations whose results aren't used. BenchmarkDotNet defeats this if you **return** the result:

```csharp
// ✗ — JIT may delete this entirely (result unused)
[Benchmark]
public void Compute() { var x = ExpensiveCalc(); }

// ✓ — return the value so it can't be eliminated
[Benchmark]
public int Compute() => ExpensiveCalc();
```

Always return the result (or assign it to a `[Benchmark]`-consumed field). For multiple values, combine them or use `Consumer`.

---

## Avoiding common measurement traps

### Don't include setup in the measurement

```csharp
// ✗ — allocating the array is measured too
[Benchmark]
public int Sum() {
    var data = new int[10000];   // allocation skews the result
    return data.Sum();
}

// ✓ — allocate in GlobalSetup
private int[] _data = null!;
[GlobalSetup] public void Setup() => _data = new int[10000];
[Benchmark] public int Sum() => _data.Sum();
```

### Cold cache vs warm cache

A benchmark that reads the same small data repeatedly runs from L1 cache — unrealistically fast vs. production cache-miss patterns. Be aware of working-set size; vary it with `[Params]` if cache effects matter.

### Constant folding

```csharp
[Benchmark]
public int Add() => 2 + 3;   // ✗ — JIT folds to a constant at compile time; measures nothing
```

Use non-constant inputs (fields, `[Arguments]`) so the work actually happens at runtime.

### Inlining hiding the work

Tiny methods get inlined, so you may measure the harness, not the method. For measuring call overhead specifically, `[MethodImpl(MethodImplOptions.NoInlining)]` — but usually you want the realistic inlined behavior.

---

## Comparing strategies

```csharp
[MemoryDiagnoser]
public class LookupBench {
    private Dictionary<int, string> _dict = null!;
    private (int, string)[] _array = null!;

    [GlobalSetup]
    public void Setup() {
        _dict = Enumerable.Range(0, 1000).ToDictionary(i => i, i => i.ToString());
        _array = _dict.Select(kv => (kv.Key, kv.Value)).ToArray();
    }

    [Benchmark(Baseline = true)]
    public string DictLookup() => _dict[500];

    [Benchmark]
    public string LinearScan() {
        foreach (var (k, v) in _array) if (k == 500) return v;
        return "";
    }
}
```

The output quantifies the dictionary's O(1) advantage over the O(n) scan — turning "obviously faster" into a number.

---

## Jobs: comparing runtimes and configurations

A **job** describes *how* the benchmarks run: which runtime, JIT, GC mode, platform, and how many iterations. Several jobs on one class run every benchmark under each configuration, side by side:

```csharp
[SimpleJob(RuntimeMoniker.Net80)]
[SimpleJob(RuntimeMoniker.Net100, baseline: true)]
[MemoryDiagnoser]
public class CrossRuntimeBenchmarks { /* ... */ }
```

This is how you measure **the perf impact of a .NET upgrade** (for example .NET 10 → .NET 11: add the newer moniker once your BenchmarkDotNet version supports it). The target frameworks must also appear in `<TargetFrameworks>`. Jobs can also compare Server vs Workstation GC (`[GcServer(true)]`), Tiered PGO on/off, x64 vs Arm64, or `[ShortRunJob]` for a quick, lower-confidence pass while iterating.

---

## Diagnosers and exporters

```csharp
[MemoryDiagnoser]                          // allocations
[DisassemblyDiagnoser(printSource: true)]  // show the JIT asm
[ThreadingDiagnoser]                       // lock contention, completed work items
[EventPipeProfiler(EventPipeProfile.GcVerbose)]  // GC events for trace tools
```

Results export to Markdown, HTML, CSV, JSON automatically (in `BenchmarkDotNet.Artifacts/`). The `DisassemblyDiagnoser` is great for verifying the JIT did (or didn't) vectorize/inline. On Windows, hardware-counter diagnosers (`[HardwareCounters(HardwareCounter.CacheMisses, HardwareCounter.BranchMispredictions)]`) explain *why* two versions differ.

---

## Where it fits in the workflow

BenchmarkDotNet sits at the **micro** end of the performance methodology ([01-Mindset.md](01-Mindset.md)):

1. **Measure the whole app** (counters, traces: [03-DotnetCounters.md](03-DotnetCounters.md), [04-DotnetTrace.md](04-DotnetTrace.md)) to find the hot method.
2. **Benchmark alternatives** for that method and pick the fastest, lowest-allocating one.
3. **Re-measure the app** to confirm the end-to-end win.

Don't benchmark code that isn't a proven hot spot. A 10× faster version of a method that takes 0.1% of request time is wasted effort.

---

## Benchmarks in CI (regression detection)

You can run benchmarks in CI to catch regressions ("this got 3× slower") before they ship. Microbenchmarks are noisy on shared CI hardware, so:
- run them in a dedicated job, on stable or dedicated runners, not on every PR if the runner is noisy;
- compare against a stored baseline and **trends or thresholds** (for example "fail if > 20% slower, or if allocations increased"), not raw absolute numbers;
- treat **Allocated** as the most stable signal. Allocation counts are deterministic, while timings are not.

The JSON exporter output, or tools built on it, makes the comparison scriptable.

---

## Common bugs / gotchas

### Running in Debug

BenchmarkDotNet **refuses** to run optimized benchmarks in Debug and warns loudly — Debug numbers are meaningless. Always `dotnet run -c Release`.

### Benchmarking inside the test project

Benchmarks are a separate concern from unit tests; put them in their own console project (`Microsoft.NET.Sdk`, `OutputType=Exe`). Running them via `dotnet test` doesn't work the same way.

### Trusting tiny differences

If the Mean intervals (Mean ± Error) overlap, the difference is **not statistically significant** — don't claim one is faster. Look at the Error/StdDev.

### Ignoring allocations

Time alone misses GC pressure. `[MemoryDiagnoser]` is almost always worth enabling, because excess allocation is the most common .NET performance culprit ([10-CommonWins.md](10-CommonWins.md)).

### Benchmarking code that isn't hot

Optimizing a micro-benchmark of code that's not a real bottleneck is wasted effort. Profile first.

### Micro-benchmark not reflecting real use

A method fast in isolation may be slow in context (contention, cache misses, larger data). Validate with whole-app profiling ([04-DotnetTrace.md](04-DotnetTrace.md)) — micro-benchmarks complement, don't replace, profiling.

---

## Summary

- BenchmarkDotNet gives **rigorous** micro-benchmarks: warmup, many iterations, statistics, allocation reporting — far more reliable than `Stopwatch`.
- Always run in **Release** in a dedicated console project.
- Use `[MemoryDiagnoser]` (allocations), `[Benchmark(Baseline=true)]` (Ratio), `[Params]` (scaling), `[GlobalSetup]` (un-measured setup).
- **Return** results to prevent dead-code elimination; avoid constant folding and measuring setup.
- Read **Mean** (with Error — overlapping = no real difference) and **Allocated** (often the real story).
- Use **jobs** to compare runtimes (a .NET upgrade) or GC modes, and **diagnosers** (disassembly, threading, hardware counters) to explain differences.
- Micro-benchmarks complement profiling: **profile first**, benchmark the proven hot path, then re-measure the whole app. Gate regressions in CI on trends and allocations.

→ Next: [03-DotnetCounters.md](03-DotnetCounters.md)
