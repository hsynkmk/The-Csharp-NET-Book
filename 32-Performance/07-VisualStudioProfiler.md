# Visual Studio Profiler

## What it is

The **Visual Studio Profiler** (Diagnostic Tools / Performance Profiler) is the **integrated** performance experience — profiling without leaving the IDE, with results linked directly to your source code. It bundles several **tools** you pick per session: **CPU Usage**, **.NET Object Allocation**, **Memory Usage** (snapshots), **Database** (EF Core/ADO.NET queries), and more. For developers already in Visual Studio, it's the **most convenient** profiler — friendlier than PerfView ([06-PerfView.md](06-PerfView.md)), with click-to-source navigation — making it the natural choice for everyday profiling during development.

```
Debug → Performance Profiler (Alt+F2)  →  pick tools  →  run  →  analyze
Tools: CPU Usage | .NET Object Allocation | Memory Usage | Database | Events | ...
```

## Why it exists

Most performance work happens at a developer's desk, against a reproduction of a slow endpoint or a memory-hungry operation. Switching to a separate tool, exporting traces and hunting down symbols slows that loop down. The Visual Studio profiler keeps it inside the IDE: profile, click the hot frame, land on the line of code, change it, profile again. Its specialized tools (Database, .NET Async, File I/O, .NET Counters) also catch problem classes that a plain CPU sampler can't show clearly, such as N+1 queries or async gaps.

---

## The key tools

| Tool | Finds |
|---|---|
| **CPU Usage** | hot methods/call trees (where time goes) — flame graph, call tree, hot path |
| **.NET Object Allocation Tracking** | what allocates and where (GC pressure — [10-CommonWins.md](10-CommonWins.md)) |
| **Memory Usage** | heap **snapshots** you compare to find growth/leaks ([05-DotnetDump.md](05-DotnetDump.md)) |
| **Database** | slow/excessive EF Core/ADO.NET queries (N+1! — [Ch19 §02](../19-EFCore/02-Querying.md)) |
| **Instrumentation** | precise call counts/timing (vs sampling) |
| **.NET Async** | async/await timing, awaits, and gaps |

You select tools for a session; CPU Usage and allocation tracking are the most-used. The standout for data apps is the **Database** tool — it surfaces every query a request runs, instantly exposing **N+1 query** problems and slow SQL ([Ch19 §09](../19-EFCore/09-Performance.md)) that are otherwise invisible.

---

## CPU Usage and click-to-source

The **CPU Usage** tool samples call stacks and presents a **call tree** and **flame graph** with a "hot path" highlight — and crucially, **double-clicking a method jumps to its source**, with per-line cost annotations. This tight loop (profile → see the hot method → click into the code → fix → re-profile) is the integrated profiler's main advantage: you stay in the IDE, and the results map directly onto the code you edit.

---

## Memory and allocation analysis

- **.NET Object Allocation Tracking** records allocations with their stacks — see which types allocate most and *where*, the targets for reducing GC pressure ([Ch09 §02](../09-MemoryPerformance/02-GarbageCollection.md)).
- **Memory Usage** takes **heap snapshots** you can **diff** — capture before and after an operation to see what grew (and didn't get collected), surfacing leaks. Click a type to see instances and **paths to root** (what's keeping them alive — like `gcroot` — [05-DotnetDump.md](05-DotnetDump.md)).

These give a GUI-driven version of the heap analysis you'd otherwise do with dotnet-dump/PerfView — friendlier for everyday use, though less deep than PerfView for the hardest cases.

---

## Live Diagnostic Tools while debugging

Separate from the full Performance Profiler, Visual Studio's **Diagnostic Tools** window runs **during a normal debug session** — showing live CPU, memory, and events as you step through code, plus the ability to take memory snapshots mid-debug. It's lighter than a full profiling session and great for quick checks while debugging, though for accurate performance numbers you should still profile a **Release** build via the Performance Profiler ([01-Mindset.md](01-Mindset.md), [02-BenchmarkDotNet.md](02-BenchmarkDotNet.md)).

---

## VS Profiler vs the alternatives

- **Visual Studio Profiler** — most **convenient** (in-IDE, click-to-source, the **Database** tool); ideal for everyday dev-time profiling on Windows.
- **PerfView** ([06](06-PerfView.md)) — **deeper** (full ETW, GC analysis) but steep/dated; for the hardest Windows investigations.
- **dotnet-trace/dump/counters** ([03](03-DotnetCounters.md)–[05](05-DotnetDump.md)) — **cross-platform**, production/containers, scriptable.
- **JetBrains dotTrace/dotMemory** ([08](08-JetBrainsTools.md)) — polished dedicated profilers, strong memory analysis.

For a developer at their desk diagnosing a slow request or allocation issue, the VS Profiler is usually the fastest path to an answer; escalate to PerfView for depth or the `dotnet-*` tools for production/Linux.

---

## Running a profiling session

- **Without the debugger** (recommended for numbers): `Debug → Performance Profiler…` (Alt+F2), choose the tools, start. Make sure the configuration is **Release**. The profiler launches the app un-debugged, so timings are realistic.
- **Attach to a running process**: in the Performance Profiler choose *Change Target → Running Process*. This is useful for a service you started separately, or for IIS / IIS Express.
- **ASP.NET Core / executable targets**: point it at a launch profile, an `.exe`, or an installed app package.
- **From the command line / CI**: `VSDiagnostics.exe` (shipped with Visual Studio) can start and stop collection agents and writes a `.diagsession` you open later in VS. That's handy on a test machine without a full IDE session.
- **Results** are saved as **`.diagsession`** files. Keep them: you can reopen them, share them, and **compare** two CPU-usage sessions to see what changed.

### Insights and BenchmarkDotNet integration

- **Auto insights** flag known patterns (for example excessive string concatenation, `async` overhead, or LINQ in a hot path) directly in the CPU and allocation views.
- **BenchmarkDotNet diagnosers for Visual Studio**: add `[CPUUsageDiagnoser]` / `[DotNetObjectAllocDiagnoser]` (package `Microsoft.VisualStudio.DiagnosticsHub.BenchmarkDotNetDiagnosers`) to a benchmark class. Each benchmark run then produces a `.diagsession`, so a micro-benchmark result comes with its full profile ([02-BenchmarkDotNet.md](02-BenchmarkDotNet.md)).

### Other tools worth knowing

| Tool | Use it for |
|---|---|
| **File I/O** | which files are read or written, how often, and how long it takes |
| **.NET Counters** | the same runtime counters as `dotnet-counters` ([03](03-DotnetCounters.md)), graphed during the session |
| **Events Viewer** | raw `EventSource`/ETW events, such as exceptions, GC events and custom events |
| **.NET Async** | each async activity's start/stop and duration, to find slow awaits and gaps where nothing ran |
| **Instrumentation** | exact call counts and durations: precise, but much higher overhead than sampling |

---

## Common bugs
### Profiling Debug builds

Debug disables optimizations and skews results. Profile **Release** for accurate numbers (the profiler warns about this) — [01-Mindset.md](01-Mindset.md).

### Ignoring the Database tool for data apps

CPU/memory profiling won't obviously reveal an **N+1 query** — the **Database** tool will (a flood of tiny queries per request). Use it for EF Core/ADO.NET apps ([Ch19 §02](../19-EFCore/02-Querying.md)).

### Confusing live Diagnostic Tools with real profiling

The debug-time Diagnostic Tools window is for quick checks, not accurate measurement (you're in Debug, under the debugger). Use the **Performance Profiler** on Release for real numbers.

### Inclusive vs exclusive / hot path

As with any profiler, read the **hot path** and distinguish inclusive vs exclusive (self) time to find the true bottleneck ([04-DotnetTrace.md](04-DotnetTrace.md)).

### Expecting PerfView-level depth

The VS profiler is convenient but less deep than PerfView for GC/allocation internals. For the hardest GC problems, escalate to PerfView ([06](06-PerfView.md)).

---

## Performance notes

Sampling (CPU Usage) adds only a few percent of overhead. Allocation tracking and instrumentation can slow the app several-fold and distort relative timings, so use them to find **what** allocates or **how often** something is called, not for absolute timing. For realistic numbers profile **Release**, without the debugger, with a warm app.

## When to use / when to avoid

- **Use** it for day-to-day profiling on Windows during development: slow requests, allocation hot spots, N+1 queries (Database tool), async gaps.
- **Avoid** it for production and Linux targets (use `dotnet-trace`/`dotnet-counters`, [03](03-DotnetCounters.md)–[05](05-DotnetDump.md)) and for the deepest GC internals or intermittent issues that need triggers (use PerfView, [06](06-PerfView.md)).

---

## Summary

- The **Visual Studio Profiler** is the **integrated**, in-IDE performance experience with **click-to-source** — bundling **CPU Usage** (hot paths, flame graph), **.NET Object Allocation** (GC pressure), **Memory Usage** (snapshot diffing + paths-to-root for leaks), and the **Database** tool (surfaces **N+1**/slow queries — [Ch19 §09](../19-EFCore/09-Performance.md)).
- Its advantage is the **tight loop**: profile → jump to the hot method in source → fix → re-profile, all in the IDE — the most convenient profiler for everyday dev-time work on Windows.
- A separate **Diagnostic Tools** window profiles **during debugging** (quick live checks), but accurate numbers require profiling a **Release** build via the Performance Profiler.
- It's **convenient but less deep** than **PerfView** (escalate for GC internals) and Windows/IDE-bound (use **dotnet-trace/dump** for cross-platform/production); JetBrains tools ([08](08-JetBrainsTools.md)) are a polished alternative.

→ Next: [08-JetBrainsTools.md](08-JetBrainsTools.md)
