# 29 — Interop, Native AOT & Build Tooling

## ⚡ 30-second answer

**P/Invoke** calls native functions from managed code; the modern form is **`[LibraryImport]`**, a **source generator** that emits the marshalling code at compile time (`[DllImport]` generates it at runtime via IL stubs, so it is not AOT-friendly). Native handles belong in a **`SafeHandle`**, never a raw `IntPtr` with a finalizer — `SafeHandle` adds critical finalization and reference counting, so it cannot be collected mid-call or leaked on an exception. **Native AOT** compiles to a self-contained native binary: instant startup, small footprint, no JIT — at the cost of **no runtime code generation** (`Reflection.Emit`, `Expression.Compile()`, `dynamic`) and **mandatory trimming**. The single recipe that makes AOT work: **replace runtime reflection with source generators.** On the build side, know `csproj` as MSBuild XML, `Directory.Build.props` for shared settings, and `.editorconfig` + analyzers for enforcing style in CI rather than in review.

---

## Core mechanics

**P/Invoke, modern form**:
```csharp
internal static partial class Native {
    [LibraryImport("kernel32.dll", SetLastError = true, StringMarshalling = StringMarshalling.Utf16)]
    [return: MarshalAs(UnmanagedType.Bool)]
    internal static partial bool DeleteFile(string path);
}
// SetLastError → read it with Marshal.GetLastWin32Error() / new Win32Exception()
```
`[LibraryImport]` requires `static partial` methods — the generator writes the body.

**Blittable types** (`int`, `double`, pointers, structs of blittable fields) have the **same layout in managed and native memory**, so they need no conversion and can be pinned directly. Non-blittable types (`string`, `bool`, `char`, arrays of non-blittable, classes) require marshalling — allocation and copying on every call.

**`SafeHandle` instead of `IntPtr`**:
```csharp
sealed class MyHandle : SafeHandleZeroOrMinusOneIsInvalid {
    public MyHandle() : base(ownsHandle: true) { }
    protected override bool ReleaseHandle() => Native.Close(handle);
}
```
Why it matters: with a raw `IntPtr` field, the GC can collect and finalize your wrapper **while a P/Invoke using that handle is still in flight**, closing the handle underneath the native call — and the handle leaks entirely if disposal is skipped. `SafeHandle` fixes both with critical finalization plus ref-counting.

**Native AOT**:
```xml
<PublishAot>true</PublishAot>
<InvariantGlobalization>true</InvariantGlobalization>   <!-- drops ICU, smaller image -->
```
```sh
dotnet publish -r linux-x64 -c Release      # per-RID; no "build once, run anywhere"
```

**Trimming annotations** — how you tell the analyzer what reflection needs:
```csharp
static void Bind([DynamicallyAccessedMembers(DynamicallyAccessedMemberTypes.PublicProperties)] Type t) { ... }

[RequiresUnreferencedCode("Uses reflection over T")]   // propagates the warning to callers
static void Legacy<T>() { ... }
```

**Build layer**:
```xml
<!-- Directory.Build.props at the repo root — applied to EVERY project below it -->
<Project>
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <Nullable>enable</Nullable>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
    <EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild>
  </PropertyGroup>
</Project>
```
Plus `Directory.Packages.props` for **central package management**, `packages.lock.json` for reproducible restores, and `.editorconfig` to drive analyzer severities.

---

## Comparison tables

| | `[DllImport]` | `[LibraryImport]` |
|---|---|---|
| Marshalling code | generated at **runtime** (IL stub) | generated at **compile time** |
| Native AOT | limited | **fully supported** |
| Method must be | `static extern` | `static partial` |
| Diagnostics | runtime failures | compile-time errors |

| | JIT (normal) | Native AOT |
|---|---|---|
| Startup | ms–hundreds of ms | **near-instant** |
| Memory / image size | larger | **much smaller** |
| Peak throughput | often **higher** (tiered + dynamic PGO) | slightly lower |
| Reflection / `Expression.Compile` | full | **restricted / unsupported** |
| Deployment | portable IL | **per-RID native binary** |

| Works in AOT | Breaks in AOT |
|---|---|
| `[LibraryImport]`, source generators | `Reflection.Emit`, `DynamicMethod` |
| STJ source-gen, `[GeneratedRegex]` | `Expression.Compile()` |
| Statically-known generics, LINQ, async | `dynamic` / the DLR |
| Minimal APIs (AOT subset) | runtime assembly loading, most Moq/Castle proxies |

---

## 🪤 Traps & gotchas

- **`Type.GetType(runtimeString)` is invisible to the trimmer** — the type is removed and you get a `null` or `MissingMethodException` *only in the published build*. Always test the trimmed/AOT output, not just `dotnet run` ([26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md)).
- **`Expression.Compile()` throws under AOT** — there is no JIT to compile the emitted IL. This silently breaks a lot of "fast reflection" code, plus most mocking libraries.
- **`bool` and `char` are not blittable** — `bool` is 1 byte in C but 4 bytes in the default Win32 marshalling, so a missing `[MarshalAs(UnmanagedType.Bool)]` corrupts values. `char` needs an explicit `CharSet`/`StringMarshalling`.
- **Wrong calling convention or struct layout** causes stack corruption that manifests *somewhere else entirely* — the nastiest class of interop bug. Set `[StructLayout(LayoutKind.Sequential)]` and match the native header exactly.
- **Forgetting `SetLastError = true`** makes `Marshal.GetLastWin32Error()` return stale garbage from an unrelated call.
- **Passing a managed array or `string` to native code that stores the pointer** — the GC can move or collect it after the call returns. Pin it (`fixed`/`GCHandle`) for the whole time native code holds it.
- **Callbacks must be kept alive** — a delegate passed to native code is collected if nothing managed references it, producing a crash on the next callback. Store it in a field.
- **`InvariantGlobalization=true`** shrinks the image but silently degrades all culture-aware comparison and formatting to invariant — wrong for user-facing text ([27-IO-Serialization.md](27-IO-Serialization.md)).
- **`TreatWarningsAsErrors` without `Directory.Build.props`** drifts per project; new projects quietly opt out of your standards.
- **`dotnet publish` ≠ `dotnet build`** for AOT/trimming — trim and AOT analysis only runs on publish, so CI must publish to catch IL2xxx/IL3xxx warnings.
- **Floating NuGet versions (`1.*`)** make builds non-reproducible. Pin versions, use central package management, and commit a lock file.

---

## ❓ Likely questions

**Q: What is P/Invoke and how has it changed?**
A: The mechanism for calling native functions from managed code. `[DllImport]` generates marshalling stubs at runtime; the modern `[LibraryImport]` source generator emits them at compile time, giving compile-time diagnostics and Native AOT support.

**Q: What does "blittable" mean and why care?**
A: The type has an identical representation in managed and native memory, so it can be passed with no conversion or copying. Non-blittable types (`string`, `bool`, arrays of them) cost marshalling on every call.

**Q: Why `SafeHandle` instead of `IntPtr`?**
A: With a raw `IntPtr`, the GC can finalize your wrapper while a native call is still using the handle, and the handle leaks if you forget to dispose. `SafeHandle` adds critical finalization plus reference counting so the handle is released exactly once, at the right time.

**Q: What is Native AOT and what do you give up?**
A: Ahead-of-time compilation to a self-contained native binary — instant startup, small memory and image size, no JIT. You give up runtime code generation (`Reflection.Emit`, `Expression.Compile`, `dynamic`), unbounded reflection, runtime assembly loading, and cross-platform portability of one build.

**Q: When would you actually use AOT?**
A: Short-lived or scale-to-zero workloads where startup dominates — CLI tools, serverless functions, sidecars, containers you want small. Not for plugin hosts, heavy-reflection frameworks, or long-running services where peak throughput matters more.

**Q: Why does trimming break reflection?**
A: The trimmer keeps only statically reachable code. A member reached through a runtime string is unreachable as far as it can tell, so it is removed.

**Q: How do you make code trim/AOT friendly?**
A: Replace runtime reflection with source generators (STJ context, `[GeneratedRegex]`, `[LoggerMessage]`, `[LibraryImport]`); annotate the reflection you cannot remove with `[DynamicallyAccessedMembers]`; and publish in CI so IL2xxx warnings fail the build.

**Q: How do you keep build settings consistent across a solution?**
A: `Directory.Build.props` at the repo root — MSBuild imports it for every project beneath, so TFM, nullable, warnings-as-errors, and analyzers live in one place. Pair it with `.editorconfig` + `EnforceCodeStyleInBuild` so style is enforced by CI, not in review.

**Q: `dotnet build` vs `publish` vs `run`?**
A: `build` compiles to IL in the output folder; `publish` produces a deployable set and is the **only** one that runs trimming/AOT/single-file; `run` builds then executes.

---

## 🎓 Senior Extra

- **The interop cost model**: a blittable P/Invoke is roughly a few nanoseconds — comparable to a virtual call. The expense is **marshalling** (string conversion, struct copying) and the **GC transition** (the runtime must mark the thread as being in preemptive mode). `[SuppressGCTransition]` removes that for very short, non-blocking native calls, but it is dangerous if the callee ever blocks.
- **`DangerousGetHandle` deserves its name** — the returned `IntPtr` is not ref-counted, so the handle can be closed by another thread mid-use. Use `DangerousAddRef`/`DangerousRelease` in a `try`/`finally` if you truly need the raw value.
- **`[UnmanagedCallersOnly]`** exports a managed static method so native code can call *into* .NET without a delegate — the AOT-friendly way to build native libraries and callbacks.
- **AOT throughput is usually slightly *lower* than JIT at steady state** — the JIT has tiered compilation and dynamic PGO with real profile data, which an AOT compiler cannot match. AOT wins on startup and footprint, not peak speed ([14-Runtime-CLR-JIT.md](14-Runtime-CLR-JIT.md)).
- **ReadyToRun (R2R)** is the middle ground: precompiled native code shipped *alongside* IL, so startup improves while the JIT can still re-optimize hot paths and full reflection keeps working. Often the right answer for a web service where AOT is too restrictive.
- **MSBuild is a dependency graph, not a script** — targets declare `Inputs`/`Outputs` for incremental builds, and properties are evaluated in a defined order (`Directory.Build.props` first, then the csproj, then `Directory.Build.targets`), which is why a property set in the wrong place appears to be ignored.
- **Central Package Management** (`Directory.Packages.props` + `ManagePackageVersionsCentrally`) removes version drift across a large solution; combined with a committed lock file and `--locked-mode` in CI, restores become reproducible.

→ Deeper: [`../14-InteropAOT/`](../16-InteropAOT/README.md), [`../15-BuildTooling/`](../30-BuildTooling/README.md) · Related: [21-Deployment-Perf-Tooling.md](21-Deployment-Perf-Tooling.md), [26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md)
