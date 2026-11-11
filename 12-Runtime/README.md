# Chapter 12 — Runtime & CLR

> The Common Language Runtime: what loads your assembly, JITs your IL, manages memory, dispatches your virtual calls. Deep internals — pair with Chapter 09 (Memory & Performance) for the language-side complement.

**Prerequisites**: comfortable with C# basics; ideally [Chapter 09](../09-MemoryPerformance/README.md) read first.

**Time to read**: ~6-8 hours.

---

## What's in this chapter

| File | What it covers |
|---|---|
| [01-CoreCLRArchitecture.md](01-CoreCLRArchitecture.md) | The pieces: type loader, JIT, GC, exception handler, threading. How they cooperate. |
| [02-JIT.md](02-JIT.md) | Just-in-time compilation, tiered compilation, OSR, PGO, ReadyToRun, what the JIT can and can't do. |
| [04-NativeAOT.md](../16-InteropAOT/04-NativeAOT.md) | Native AOT in detail — when, limits, what it disables, how to make code AOT-friendly. |
| [02-GarbageCollection.md](../09-MemoryPerformance/02-GarbageCollection.md) | Generations, LOH, POH, write barriers, server vs workstation GC, DATAS (.NET 10 default), background GC. |
| [03-RuntimeTypeSystem.md](03-RuntimeTypeSystem.md) | Method tables, vtables, generic instantiation, devirtualization, value-type specialization. |
| [04-Assemblies.md](04-Assemblies.md) | Assembly loading, AssemblyLoadContext, lazy load, isolated extensibility. |
| [05-Metadata.md](05-Metadata.md) | Tokens, signatures, attributes, the metadata reader, reflection internals. |
| [18-ThreadPoolInternals.md](../08-Concurrency/18-ThreadPoolInternals.md) | Thread pool internals, hill climbing, work stealing, IO completion ports, modern Task scheduling. |
| [06-PInvokeInternals.md](../16-InteropAOT/06-PInvokeInternals.md) | Marshaling stub generation, LibraryImport, SuppressGCTransition, blittable types. |
| [Questions.md](Questions.md) | ~30 drilling questions. |
| [Coding.md](Coding.md) | Inspect IL, JIT'd code, GC, AssemblyLoadContext, marshaling. |

---

## Learning objectives

After this chapter you should be able to:
- Explain how IL becomes machine code, including tiered compilation.
- Describe GC's generational design, when each collection happens, and what triggers them.
- Read a method table dump (`dotnet-dump`).
- Choose between server/workstation/DATAS GC modes.
- Author Native-AOT-friendly code, knowing what's disabled.
- Use AssemblyLoadContext for plugin isolation.

→ Begin: [01-CoreCLRArchitecture.md](01-CoreCLRArchitecture.md)
