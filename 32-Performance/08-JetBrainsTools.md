# JetBrains dotTrace and dotMemory

## What it is

JetBrains' **dotTrace** (performance/CPU profiler) and **dotMemory** (memory profiler) are commercial, polished, dedicated profiling tools — part of the JetBrains .NET suite (and integrated with Rider and Visual Studio). They overlap with the Visual Studio profiler ([07-VisualStudioProfiler.md](07-VisualStudioProfiler.md)) but are often praised for their **UX, analysis depth, and memory-investigation workflows** — and they're **cross-platform** (Rider runs on Windows/macOS/Linux), unlike PerfView. For teams using Rider, or wanting best-in-class memory analysis, they're a strong choice.

## Why it exists

Some investigations need more than a sampled call tree: a **timeline** that shows what every thread was doing second by second (blocked on a lock? waiting on I/O? GC?), or a memory profiler that explains *why* objects survive and points out known leak patterns automatically. JetBrains' dotTrace and dotMemory are polished, dedicated tools for exactly those questions. They work standalone, inside Rider, or inside Visual Studio (ReSharper), on Windows, Linux and macOS.

---

## dotTrace — performance profiling

**dotTrace** profiles where time goes, with several profiling modes that trade detail vs overhead:

| Mode | What |
|---|---|
| **Sampling** | low-overhead statistical CPU (like dotnet-trace — [04](04-DotnetTrace.md)) — the default |
| **Tracing** | precise call counts/timing (higher overhead) |
| **Line-by-line** | per-line timing within methods (highest detail) |
| **Timeline** | time-correlated view of threads, async, I/O, GC, lock contention |

The **Timeline** mode is a standout — it shows activity over time across threads, making **async/await** flow, **lock contention**, **thread-pool starvation**, and I/O waits visible in a way pure call-tree profilers don't. Combined with strong call-tree/flame-graph views and source navigation, dotTrace is excellent for diagnosing both CPU hot spots and *concurrency*/latency issues ([Ch08](../08-Concurrency/README.md)).

---

## dotMemory — memory profiling

**dotMemory** is widely regarded as best-in-class for .NET memory analysis. It captures **heap snapshots** and provides rich analysis to find leaks and excessive allocations:

- **Snapshot comparison** — diff two snapshots to see exactly what grew between them (the leak-hunting workflow — [05-DotnetDump.md](05-DotnetDump.md)).
- **Retention paths** — for any object, see *what's keeping it alive* (the chain to the GC root — the `gcroot` equivalent, but graphical) — the key to finding *why* something leaks.
- **Automatic inspections** — it flags common problems: objects rooted by **event handlers** (un-unsubscribed — [Ch05](../05-DelegatesEvents/README.md)), strings/duplicates, sparse arrays, leaked disposables.
- **Allocation profiling** — what allocates and where, to cut GC pressure ([10-CommonWins.md](10-CommonWins.md)).

Its graphical retention-path analysis and automatic leak inspections make memory investigations much faster than command-line SOS ([05-DotnetDump.md](05-DotnetDump.md)) for most developers.

---

## How they compare

| | JetBrains dotTrace/dotMemory | VS Profiler ([07](07-VisualStudioProfiler.md)) | PerfView ([06](06-PerfView.md)) | dotnet-* ([03](03-DotnetCounters.md)–[05](05-DotnetDump.md)) |
|---|---|---|---|---|
| Cost | commercial | included with VS | free | free |
| Platform | cross-platform (Rider) | Windows/VS | Windows | cross-platform |
| UX | polished, strong memory UX | convenient, in-IDE | powerful but steep | CLI |
| Best for | Rider users, deep memory analysis | everyday VS dev | deepest GC/CLR (Windows) | production/containers, triage |

All find the same problems; the choice is about **ecosystem and workflow**. Rider users get dotTrace/dotMemory integrated; VS users have the built-in profiler; everyone has the free cross-platform `dotnet-*` tools for production. dotMemory's memory-analysis UX is a frequent reason teams pay for it.

---

## When they shine

- **Memory leaks / retention puzzles** — dotMemory's graphical retention paths + automatic inspections quickly answer "why is this still alive?" (faster than SOS for most).
- **Concurrency/latency issues** — dotTrace's **Timeline** mode exposes async waits, lock contention, and thread-pool starvation visually.
- **Rider-based teams** — integrated profiling without leaving the IDE, cross-platform.

For production/Linux/container triage you'll still use the **`dotnet-*`** tools ([03](03-DotnetCounters.md)–[05](05-DotnetDump.md)); JetBrains tools shine at the developer's desk for deep, comfortable analysis.

---

## Profiling modes in practice

| dotTrace mode | How it works | Use for |
|---|---|---|
| **Sampling** | periodic stack snapshots; low overhead | the first look at where CPU time goes |
| **Tracing** | instruments every call; exact call counts | "how many times is this called?"; small focused scenarios |
| **Line-by-line** | instruments every statement; very slow | pinpointing the hot line inside one method |
| **Timeline** | records thread states, events and stacks over time | **async/await flow, lock contention, thread-pool starvation, UI freezes, GC pauses** |

**Timeline** is the one people come back for. Filter the time range to the slow request, filter to "blocked" or "lock contention", and the stack that held everyone up is right there.

## dotMemory workflow for a leak

1. Start the app under dotMemory and reach a steady state.
2. **Get snapshot #1**, then perform the suspicious operation N times (open and close a window, run a request loop).
3. **Get snapshot #2**, then **compare** the snapshots. Sort by *new objects that survived* and *size delta*.
4. Open the growing type → **key retention paths**. dotMemory groups the reference chains (for example `static EventAggregator → List<Handler> → MyViewModel`).
5. Check the **automatic inspections**: event-handler leaks, duplicate strings, sparse arrays, finalizable objects, WPF binding leaks.

## Command-line and CI usage

- The **dotTrace / dotMemory command-line tools** (free to download) capture snapshots without the GUI, which is useful on a test server or inside a container.
- The **dotMemory Unit** testing framework asserts on memory in unit tests, for example "no instances of `OrderViewModel` survive after closing the view". It turns leak fixes into regression tests.
- Snapshots (`.dtp`, `.dmw`) can be copied and analyzed on another machine.

---

## Common bugs
### Profiling Debug builds

Same rule as every profiler: measure **Release** for accurate numbers ([01-Mindset.md](01-Mindset.md)).

### Choosing the wrong dotTrace mode

Sampling (low overhead) for general CPU; tracing/line-by-line (high overhead) only when you need precise counts. High-overhead modes distort timing — don't use them for steady-state measurement.

### Expecting them on production servers

These are developer-desk tools (commercial, GUI). For production/containers, use the cross-platform **`dotnet-*`** tools and analyze offline.

### Ignoring automatic inspections

dotMemory's automatic inspections flag common leaks (event handlers, etc.) — don't skip them; they often point straight at the problem.

### Snapshot timing for leaks

As with any heap analysis, compare **two snapshots over time** to find what's growing — a single snapshot shows state, not growth ([05-DotnetDump.md](05-DotnetDump.md)).

---

## Performance notes

Sampling and timeline have modest overhead. Tracing and line-by-line can slow the app by 10× or more and distort relative timings, so use them only on narrow scenarios. Memory snapshots pause the process while the heap is walked, and big heaps produce big snapshot files.

## When to use / when to avoid

- **Use** dotTrace Timeline for concurrency and latency problems, and dotMemory for leaks and retention analysis, especially if you already work in Rider or ReSharper, or need a cross-platform GUI profiler.
- **Avoid** them when licensing isn't available (they're commercial; the free alternatives are PerfView, the VS profiler and the `dotnet-*` tools), or for always-on production telemetry (use metrics and traces, [26-Observability](../26-Observability/README.md)).

---

## Summary

- **dotTrace** (CPU/performance) and **dotMemory** (memory) are JetBrains' polished, **cross-platform** (Rider) dedicated profilers — overlapping with the VS profiler but praised for UX and depth, especially **memory analysis**.
- **dotTrace** offers sampling/tracing/line-by-line plus a standout **Timeline** mode that visualizes threads, **async**, **lock contention**, and **thread-pool starvation** over time — great for concurrency/latency issues.
- **dotMemory** excels at leaks: **snapshot comparison**, graphical **retention paths** (why an object is alive), and **automatic inspections** (e.g., un-unsubscribed event handlers) — faster than CLI SOS for most ([05-DotnetDump.md](05-DotnetDump.md)).
- All profilers find the same problems; choose by **ecosystem/workflow** (Rider → JetBrains, VS → built-in, deepest Windows GC → PerfView, production/Linux → `dotnet-*`). Profile **Release**, pick the right overhead mode, and diff snapshots over time.

→ Next: [09-ETW-EventPipe.md](09-ETW-EventPipe.md)
