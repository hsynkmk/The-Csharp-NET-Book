# PerfView

## What it is

**PerfView** is Microsoft's free, open-source, **Windows-only** performance-analysis tool, and the deepest CLR analysis tool there is. It's built on **ETW (Event Tracing for Windows)** ([09-ETW-EventPipe.md](09-ETW-EventPipe.md)). It captures extremely detailed traces covering CPU samples, allocations, GC, JIT, exceptions, the thread pool, lock contention, disk and network I/O, and any custom `EventSource` events, and it provides analysis views that no other free tool matches. The best known are **CPU stacks with grouping and folding**, and **GC and heap analysis**. The UI is terse and dated, but the .NET runtime team itself uses PerfView to investigate performance.

```
PerfView.exe → Collect → Collect… → [Start Collection] → reproduce the problem → [Stop] → open the .etl.zip
Views:  CPU Stacks | Thread Time Stacks | GC Heap Alloc Ignore Free | GCStats | JITStats | Events | Any Stacks
```

PerfView is a single, xcopy-deployable `.exe` (download it from the `microsoft/perfview` GitHub releases). There's nothing to install, which is convenient for production servers.

## Why it exists

Sampling profilers show you *where CPU goes*, but many .NET performance problems are about **why**: GC pauses, allocation churn, lock contention, thread-pool starvation, JIT time at startup, or a blocking call that keeps a thread waiting while consuming no CPU at all. ETW records all of these as events with stacks, system-wide and with low overhead. PerfView turns that firehose into usable views. The `dotnet-*` tools ([03](03-DotnetCounters.md)–[05](05-DotnetDump.md)) cover the cross-platform basics. PerfView is what you reach for when the basics aren't enough.

---

## Collecting a trace

### From the GUI

`Collect → Collect…`, then tick options:
- **Zip** (on by default) packs the trace with the symbol information it needs, so you can analyze it on another machine.
- **Merge** is needed for traces that will be moved between machines.
- **Thread Time** records context switches, so you also see time spent **blocked** (I/O, locks, `Task.Wait`), not just CPU.
- **.NET Alloc** / **.NET SampAlloc**: allocation stacks (sampled roughly every 100 KB by default, which keeps overhead low).
- **GC Only** / **GC Collect Only**: very low-overhead collection of GC events only, suitable for long runs in production.

### From the command line (scriptable, works over remote sessions)

```bat
:: CPU + blocked time for 60 seconds, no GUI
PerfView.exe /AcceptEULA /NoGui /ThreadTime /MaxCollectSec:60 collect trace.etl

:: Only GC events: tiny overhead, fine for hours in production
PerfView.exe /AcceptEULA /NoGui /GCCollectOnly collect gc.etl

:: Circular buffer, stop automatically when a trigger fires
PerfView.exe /AcceptEULA /NoGui /CircularMB:500 /StopOnGCOverMsec:500 collect longgc.etl
PerfView.exe /AcceptEULA /NoGui /StopOnPerfCounter:"Processor:% Processor Time:_Total>90" collect hicpu.etl
PerfView.exe /AcceptEULA /NoGui /StopOnException:"TimeoutException" collect timeout.etl
```

**Triggers** are the killer feature for intermittent problems. Run PerfView with a circular buffer (it keeps only the last N MB), and it stops itself the moment the problem happens: a GC over 500 ms, CPU above 90%, a specific exception. The trace then contains exactly the seconds leading up to the incident.

### Heap snapshots

`Memory → Take Heap Snapshot` dumps the managed heap graph of a running process (like `dotnet-gcdump`, [05-DotnetDump.md](05-DotnetDump.md)). PerfView can also open `.gcdump` files captured on Linux.

---

## The main views

| View | Answers | Notes |
|---|---|---|
| **CPU Stacks** | Where does CPU time go? | sampled every ~1 ms per CPU; inclusive/exclusive time; callers/callees; flame graph |
| **Thread Time Stacks** | Where does *wall-clock* time go, including blocking? | needs `/ThreadTime`; shows `BLOCKED_TIME` with the blocking stacks |
| **GCStats** | How much time does the GC take? Which gens, which pauses? | per-GC table: generation, reason, pause ms, promoted bytes, heap sizes |
| **GC Heap Alloc Ignore Free** | Which stacks allocate the most bytes? | the target list for allocation reduction |
| **Heap snapshot (`.gcdump`)** | What's alive, and what roots it? | "RefTree"/"Paths to root" to find leak roots |
| **JITStats** | What was JIT-compiled, how long it took, which tier | startup analysis; R2R effectiveness ([34-Deployment/06-ReadyToRun.md](../34-Deployment/06-ReadyToRun.md)) |
| **Events** | Raw events, filterable by name and process | exceptions, custom `EventSource` events, ASP.NET Core events |
| **Any Stacks** | Stacks for any event type | e.g. stacks of every exception thrown, every contention event |

### Reading CPU stacks: inclusive vs exclusive

- **Exclusive** time is time spent *in that frame itself*. A high exclusive time means this method's own code is hot.
- **Inclusive** time is the frame **plus everything it calls**. A high inclusive time with a low exclusive time means the cost is further down.

Start in **By Name** sorted by exclusive time to find the hot leaves. Then switch to **Callers** to see *who* calls them, and to **CallTree** to walk top-down from your entry points.

---

## Grouping and folding: the key skill

Raw stacks are dominated by framework frames. Two text boxes at the top of every stack view reshape the data:

- **GroupPats** (grouping patterns) collapse many frames into one. The default `[group module entries]` turns every call into a module as one node, so `System.Private.CoreLib!*` becomes a single "entry into CoreLib" frame. You can write your own patterns:

  ```
  {%}!System.Text.Json.*->JSON;{%}!Microsoft.EntityFrameworkCore.*->EFCore
  ```

- **FoldPats** fold small or uninteresting frames into their callers, for example `ntoskrnl!%ServiceCopyEnd`. **FoldPct** folds every frame under a percentage threshold, such as 1%.
- **IncPats / ExcPats** include or exclude stacks that contain a pattern. For example, set `IncPats=MyCompany` to see only stacks that pass through your code.

With the right grouping, a 2 GB trace turns into a handful of lines: "40% in `OrderService.Price` → 70% of that in JSON serialization → 90% of that allocating strings." That's the investigation done.

### Diffing two traces

Open a "before" and an "after" trace and use `Diff` (in the stack-viewer menu) to get a stack view of the *difference*. It's ideal for confirming that an optimization helped, or for finding what regressed between two builds.

---

## Typical workflows

- **CPU bottleneck**: collect with `/ThreadTime` under realistic load → **CPU Stacks** → group framework frames → find the highest exclusive-time frames in *your* code → check their callers.
- **"Slow but CPU is low"**: **Thread Time Stacks** → look at `BLOCKED_TIME`. Typical findings are sync-over-async (`Task.Wait`), lock contention, synchronous I/O, or `Thread.Sleep` ([08-Concurrency/17-CommonAsyncBugs.md](../08-Concurrency/17-CommonAsyncBugs.md)).
- **GC pressure**: **GCStats** (how many Gen2 GCs, what pause times, induced GCs?) → **GC Heap Alloc** stacks (who allocates?) → reduce allocations ([10-CommonWins.md](10-CommonWins.md), [09-MemoryPerformance/02-GarbageCollection.md](../09-MemoryPerformance/02-GarbageCollection.md)).
- **Memory leak**: take two heap snapshots minutes apart → diff them → follow the growing type's **paths to root** to the static field, event subscription or cache that holds it ([09-MemoryPerformance/13-MemoryLeaks.md](../09-MemoryPerformance/13-MemoryLeaks.md)).
- **Startup**: **JITStats**, plus CPU stacks for the first seconds. Methods JIT-compiled at Tier 0 that R2R could have precompiled show up there.

---

## Symbols

PerfView resolves native frames through symbol servers. Set `_NT_SYMBOL_PATH` (for example `srv*C:\Symbols*https://msdl.microsoft.com/download/symbols`) or use `File → Set Symbol Path`. Managed frames from JIT-compiled code are resolved from the trace's rundown events, so they don't need PDBs. Frames from R2R/NGEN images and native code do. Unresolved frames appear as `?!?`. When you see those, select them and choose **Lookup Symbols**.

---

## PerfView vs the cross-platform tools

| | PerfView | `dotnet-counters` / `dotnet-trace` / `dotnet-dump` |
|---|---|---|
| Platform | **Windows only** (ETW; it can *open* `.nettrace` and `.gcdump` files from Linux) | **cross-platform** (EventPipe) |
| Scope | system-wide: all processes, kernel, disk, network | one .NET process |
| Blocked-time analysis | **yes** (`/ThreadTime`) | limited |
| Analysis UI | deepest (grouping/folding, diff, GC views) | none built in (use VS, PerfView or speedscope) |
| Best for | hard GC/CPU/allocation/startup investigations on Windows | live triage, containers, Linux, scripted collection |

They complement each other. Collect on Linux with `dotnet-trace`, then open the `.nettrace` in PerfView on a Windows machine to use its analysis views.

---

## Common bugs

### Profiling without load, or for the wrong window

A trace of an idle app shows nothing useful. Reproduce the real workload, and use triggers and a circular buffer for intermittent issues.

### Not grouping or folding

Reading raw stacks dominated by BCL frames leads to "everything is in CoreLib" conclusions. Group by module and include-filter to your namespaces.

### Confusing CPU time with wall-clock time

CPU Stacks can't show time spent waiting. If requests are slow but CPU is low, collect with `/ThreadTime` and read **Thread Time Stacks**.

### Inclusive vs exclusive

Optimizing a frame with high inclusive but tiny exclusive time does nothing; the cost lives in its callees. Follow the tree down.

### Huge traces

Full collection with stacks on every event can produce gigabytes per minute. Use `/MaxCollectSec`, `/CircularMB`, sampled allocation (`.NET SampAlloc`) or `/GCCollectOnly` to keep traces manageable.

### Missing symbols

`?!?` frames hide the culprit. Configure the symbol path and look up symbols for the modules that matter.

### Expecting it on Linux

PerfView collects only on Windows. On Linux and in containers, collect with `dotnet-trace`/`dotnet-gcdump` and analyze the files in PerfView on Windows.

---

## Performance notes

- ETW collection overhead is low for sampling (CPU stacks), and moderate for `/ThreadTime` and detailed allocation events. `/GCCollectOnly` is cheap enough for long production runs.
- Collecting is safe on production servers when it's time-boxed. Analysis (symbol resolution, opening traces) is heavy, so do it on a workstation, which is why `Zip`/`Merge` exist.

## When to use / when to avoid

- **Use** it for the hardest Windows investigations: intermittent GC pauses, allocation storms, blocked-time analysis, startup/JIT analysis, comparing builds with diff.
- **Avoid** it for quick triage (start with `dotnet-counters`), for Linux and container collection (use `dotnet-trace`), and for casual development-time profiling, where the Visual Studio ([07](07-VisualStudioProfiler.md)) and JetBrains ([08](08-JetBrainsTools.md)) profilers are friendlier.

---

## Summary

- **PerfView** is Microsoft's free, **Windows-only**, ETW-based profiler, and the deepest .NET analysis tool: CPU and **thread-time** stacks, **GCStats**, allocation stacks, heap snapshots, JIT stats and any ETW event.
- Collect from the GUI or the **command line**, with **triggers** (`/StopOnGCOverMsec`, `/StopOnPerfCounter`, `/StopOnException`) and **circular buffers** to catch intermittent problems.
- The essential skill is **grouping/folding** (GroupPats, FoldPats, IncPats) plus reading **inclusive vs exclusive** time. **Diff** two traces to prove a fix.
- It complements the cross-platform `dotnet-*` tools: collect anywhere, analyze in PerfView.

→ Next: [07-VisualStudioProfiler.md](07-VisualStudioProfiler.md)
