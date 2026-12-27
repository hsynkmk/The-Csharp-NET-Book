# GC Control & Tuning

## What it is

The garbage collector tunes itself, and most apps should leave it alone. This file covers the exceptions: how to **see** what the GC does from inside the app, which **settings** are worth knowing, how to ask for **fewer pauses** for a while, and how to lay out data so the CPU can read it quickly.

The order matters. Do the first step that solves your problem:

```mermaid
flowchart TD
    A[Memory or pause problem] --> B{Measured?}
    B -->|no| M["Measure: dotnet-counters,<br/>GC.GetGCMemoryInfo"]
    M --> B
    B -->|yes| C{What is high?}
    C -->|allocation rate| D["Allocate less:<br/>spans, pooling, structs"]
    C -->|gen 2 size keeps growing| E["Find the leak:<br/>gcdump, gcroot"]
    C -->|memory of an idle service| F["GC settings:<br/>ConserveMemory, heap limit"]
    C -->|rare long pauses| G["Background GC on,<br/>smaller live heap,<br/>latency mode"]
```

---

## Reading GC data from code

`dotnet-counters` is the first tool for a running process ([32-Performance/03-DotnetCounters.md](../32-Performance/03-DotnetCounters.md)). In code, for a health endpoint or a test:

```csharp
GCMemoryInfo info = GC.GetGCMemoryInfo(GCKind.Any);          // data about the last GC

long heapMb      = info.HeapSizeBytes / 1_000_000;
long limitMb     = info.TotalAvailableMemoryBytes / 1_000_000;   // respects the container limit
double pausePct  = info.PauseTimePercentage;                     // since the process started
long looseMb     = info.FragmentedBytes / 1_000_000;             // free space between objects
int gen2         = GC.CollectionCount(2);
TimeSpan paused  = GC.GetTotalPauseDuration();
```

To check that a method doesn't allocate, count the bytes on the current thread. This also makes a good regression test:

```csharp
[Fact]
public void Parsing_a_line_does_not_allocate()
{
    LineParser.TryParse("42;19.99", out _);                      // warm up first (JIT, static fields)

    long before = GC.GetAllocatedBytesForCurrentThread();
    LineParser.TryParse("42;19.99", out _);
    long allocated = GC.GetAllocatedBytesForCurrentThread() - before;

    Assert.Equal(0, allocated);
}
```

`GC.GetTotalAllocatedBytes()` does the same for the whole process. `GC.GetGeneration(obj)` reports 2 for objects on the large object heap and the pinned object heap, because they're collected together with Gen 2.

---

## Settings that matter

Set them in the project file or in `runtimeconfig.template.json`. Environment variables are handy for trying something without a new build.

| Setting (`.csproj`) | Environment variable | When to change it |
|---|---|---|
| `ServerGarbageCollection` | `DOTNET_gcServer=1` | on by default for ASP.NET Core. Turn it off for many small processes on one machine |
| `ConcurrentGarbageCollection` | `DOTNET_gcConcurrent=0` | leave it on. It lets Gen 2 collections run mostly in the background |
| `GarbageCollectionAdaptationMode` | `DOTNET_GCDynamicAdaptationMode=0` | turns off DATAS, for services that need maximum throughput and have memory to spare |
| `System.GC.ConserveMemory` (runtimeconfig) | `DOTNET_GCConserveMemory=5` | 1 to 9: compact more often, use less memory, spend more CPU |
| `System.GC.HeapHardLimitPercent` (runtimeconfig) | `DOTNET_GCHeapHardLimitPercent=3C` | cap the heap, for example when native memory needs room in the container |

**Environment variables are read as hexadecimal.** `DOTNET_GCHeapHardLimitPercent=60` means 96 percent. For 60 percent write `3C`. Values in `runtimeconfig.json` are normal decimal numbers.

Print the settings that are really active once at startup. It ends many discussions:

```csharp
foreach (var (name, value) in GC.GetConfigurationVariables())
    logger.LogInformation("GC {Name} = {Value}", name, value);
```

---

## Asking for fewer pauses

### Latency modes

`GCSettings.LatencyMode` changes how willing the GC is to stop your app:

| Mode | Effect | Use |
|---|---|---|
| `Interactive` | the default: background Gen 2 collections | normal |
| `SustainedLowLatency` | avoids blocking Gen 2 collections as long as memory allows. The heap gets bigger | hours of trading or live control, with spare memory |
| `LowLatency` | suppresses Gen 2 collections. Workstation GC only | a few seconds at most |
| `Batch` | no background GC: best throughput, longest pauses | offline number crunching |

```csharp
var previous = GCSettings.LatencyMode;
try
{
    GCSettings.LatencyMode = GCLatencyMode.SustainedLowLatency;
    RunTradingSession();
}
finally { GCSettings.LatencyMode = previous; }
```

### No-GC regions

For a short, critical piece of code you can reserve the memory in advance. As long as you stay within the budget, no collection happens:

```csharp
if (GC.TryStartNoGCRegion(totalSize: 10_000_000))        // reserve 10 MB
{
    try { ProcessFrame(); }
    finally
    {
        if (GCSettings.LatencyMode == GCLatencyMode.NoGCRegion)
            GC.EndNoGCRegion();
    }
}
```

The check in `finally` is needed. If the code allocates more than the budget, the GC runs anyway and the region ends by itself. Calling `EndNoGCRegion` then throws an `InvalidOperationException`.

The setting applies to the **whole process**: other threads use up the same budget. This fits a game loop or an audio app, not a web server.

### Compacting the large object heap once

The LOH isn't compacted by default, so freeing many large arrays leaves holes. After a rare event such as a big import, you can ask for one compaction:

```csharp
GCSettings.LargeObjectHeapCompactionMode = GCLargeObjectHeapCompactionMode.CompactOnce;
GC.Collect();          // blocking. The setting goes back to Default afterwards
```

In a small test with 400 arrays of 200 KB, half of them freed, the LOH shrank from 79 MB (39 MB of it holes) to 40 MB. If you need this regularly, pool the arrays instead ([07-ArrayPool.md](07-ArrayPool.md)).

### Telling the GC about native memory

If a small managed object owns a large native buffer, the GC sees only the small object and is in no hurry. `GC.AddMemoryPressure(bytes)` makes it collect earlier. Call `RemoveMemoryPressure` with the same number when you free the buffer. It's only a hint for objects that rely on a finalizer. With `Dispose` and `SafeHandle` you don't need it.

---

## Lay out data for the CPU

Allocating less isn't only about the GC. The CPU reads memory in **cache lines** of 64 bytes (128 on some ARM chips). Data that sits together arrives together. A jump to a random address can cost a hundred times more than a value that's already in the cache.

An array of classes is an array of **addresses**. An array of structs is the data itself:

```mermaid
flowchart LR
    subgraph C["Particle[] with a class"]
        direction LR
        r1[ref] -.-> o1[object]
        r2[ref] -.-> o2[object]
        r3[ref] -.-> o3[object]
    end
    subgraph S["Particle[] with a struct"]
        direction LR
        s1["X Y Z"] --- s2["X Y Z"] --- s3["X Y Z"]
    end
```

Adding up one field of 2 million items on one test machine (your numbers will differ):

| Layout | Time |
|---|---|
| array of classes, objects scattered in memory | about 18 ms |
| array of structs | about 1.5 ms |
| separate `float[]` for the field | about 0.8 ms |

The third version, "structure of arrays", loads only the values it needs and is also the layout that SIMD likes ([14-BCL/01-Numerics.md](../14-BCL/01-Numerics.md)).

The **order of access** counts too. In a `int[4000, 4000]`, row by row took 20 to 30 ms, and column by column about 60 ms: the same work, but every step lands on another cache line.

This matters in hot loops over large arrays. For a list of 200 orders, use the design that reads best.

---

## Common bugs

### Calling `GC.Collect()` "to help"

It promotes objects that would have died young to an older generation, and pauses the app. Fair uses: a memory test, or once after a big one-time job.

### Setting an environment variable in decimal

`DOTNET_GCConserveMemory=5` is fine, `DOTNET_GCHeapHardLimitPercent=80` isn't (it's 128). Check with `GC.GetConfigurationVariables()`.

### Setting the heap limit equal to the container limit

Threads, JIT-compiled code and socket buffers need memory outside the GC heap. The default of 75 percent leaves room for them. Go higher only after measuring.

### Tuning before measuring

In most services with GC trouble, a few lines of code cause most of the allocations. Finding them helps more than any setting ([32-Performance/04-DotnetTrace.md](../32-Performance/04-DotnetTrace.md)).

---

## Summary

- Measure first: `dotnet-counters` from outside, `GC.GetGCMemoryInfo` and `GetAllocatedBytesForCurrentThread` from inside.
- Few settings matter: server or workstation, DATAS, `ConserveMemory` and the heap limit. Environment variables are **hexadecimal**.
- `SustainedLowLatency` and no-GC regions trade memory for fewer pauses. They affect the whole process.
- For hot loops, keep the data together: structs in arrays, one array per field, and access in memory order.

→ Continue to: [Questions.md](Questions.md)
