# Chapter 16 — Interop, Native AOT & Trimming

> Talking to native code, owning unmanaged resources safely, and publishing your app as a small, fast, single-binary native executable.

**Prerequisites**: [Chapter 09 — Memory & Performance](../09-MemoryPerformance/README.md), [Chapter 12 — Runtime](../12-Runtime/README.md), [Chapter 15 — I/O](../15-IO/README.md).

**Time to read**: ~5-6 hours.

---

## What's in this chapter

| File | What it covers |
|---|---|
| [01-PInvoke.md](01-PInvoke.md) | `[DllImport]`, the classic interop. `[LibraryImport]` (C# 11+) source-generated marshaling. Strings, structs, callbacks, pointers. |
| [02-SafeHandle.md](02-SafeHandle.md) | Wrapping a native handle with critical finalization, ref counting during P/Invoke, why `IntPtr` + finalizer is the wrong way. |
| [03-COMInterop.md](03-COMInterop.md) | Windows-specific COM interop, `[ComImport]`, RCWs and CCWs, when modern code still encounters this. |
| [04-NativeAOT.md](04-NativeAOT.md) | `PublishAot=true`: how the ILC toolchain works, why the limitations exist, what stays the same, source-generator recipe, AOT vs JIT, .NET 10/11 improvements. |
| [05-Trimming.md](05-Trimming.md) | The trimmer, `IsTrimmable`, `DynamicallyAccessedMembers`, trim warnings, feature switches, the path to AOT-friendly code. |
| [06-PInvokeInternals.md](06-PInvokeInternals.md) | What the runtime does on a P/Invoke call: stubs, marshalling, GC transitions, `SuppressGCTransition`, blittable types. |
| [Questions.md](Questions.md) | ~15 questions. |
| [Coding.md](Coding.md) | ~10 problems: write a `LibraryImport` wrapper, build an AOT console app, fix trim warnings. |

Publishing modes (framework-dependent, self-contained, single-file, ReadyToRun, AOT) are in [Chapter 34 §01 — Deployment](../34-Deployment/01-PublishModes.md).

→ Begin: [01-PInvoke.md](01-PInvoke.md)
