# Native AOT

## What it is

Native AOT (Ahead-Of-Time) compiles your .NET app to a **single, self-contained native executable** at publish time. No JIT, no IL, no .NET runtime installed on the target — just machine code, like a C++ program.

```xml
<PropertyGroup>
  <PublishAot>true</PublishAot>
</PropertyGroup>
```

```bash
dotnet publish -r win-x64 -c Release
# produces a single native .exe, no runtime dependency
```

The output is a native binary with the GC and minimal runtime statically linked in. There's no JIT compiler in the final image.

```
JIT model:  ship IL  →  CoreCLR loads it  →  JIT compiles each method at runtime (tiered, with PGO)
AOT model:  compile everything to native at publish  →  run the native binary directly
```

---

## How the AOT toolchain works

```bash
dotnet publish -c Release -r linux-x64        # with <PublishAot>true</PublishAot> in the project
```

1. **Whole-program analysis.** The ILC (IL Compiler) starts at your entry point and walks every reachable method and type. Anything unreachable is **trimmed** away.
2. **Ahead-of-time codegen.** Reachable IL is compiled to native object code. ILC uses the **same RyuJIT code generator** the JIT uses, just at build time.
3. **Static runtime linking.** A cut-down runtime (GC, type system, exception handling, threading; no JIT) is linked in.
4. **Native link.** The platform linker (MSVC `link.exe` on Windows, clang/`ld` on Linux/macOS) produces the final executable. That's why AOT needs the platform's native toolchain installed (Visual Studio's "Desktop development with C++" workload on Windows, `clang` and `zlib` dev packages on Linux).

The output targets exactly **one RID** (`win-x64`, `linux-arm64`, `osx-arm64`, …). There's no IL, no JIT and no `runtimeconfig.json`-based runtime resolution. Cross-OS compilation isn't supported: you build Linux binaries on Linux (or in a Linux container).

---

## Why it exists — the benefits

| Benefit | Detail |
|---|---|
| **Fast startup** | No JIT warmup. Starts in ~milliseconds vs ~tens-hundreds ms. |
| **Low memory** | No JIT, smaller runtime footprint. |
| **Small size** | Trimmed + AOT: tens of MB (or less), self-contained. |
| **No runtime install** | Target machine needs nothing — single file. |
| **Predictable perf** | No JIT/tiering jitter; consistent latency. |
| **Harder to decompile** | Native code, no IL. |

Ideal for: CLI tools, serverless/Lambda functions (cold-start sensitive), microservices, containers, and anywhere a small, fast-starting, dependency-free binary matters.

---

## The cost — limitations

Native AOT trades flexibility for these wins. Things that **don't work**:

1. **No runtime code generation**:
   - `Reflection.Emit` / `DynamicMethod`: throws `PlatformNotSupportedException` (`RuntimeFeature.IsDynamicCodeSupported` is `false`).
   - `Expression.Compile()`: doesn't throw, but silently falls back to the **expression interpreter**, which is much slower (and annotated `RequiresDynamicCode`, so you get `IL3050`). Code that compiles expressions in a hot path (some mappers, ORMs, validation libraries) gets dramatically slower.
   - `dynamic` (the C# runtime binder): not supported.
   - Runtime assembly loading (`Assembly.LoadFile` of code that wasn't compiled in): not supported, so there are no plugins.

2. **Limited reflection**:
   - Reflection works only on what the AOT compiler can statically determine is used. Unbounded reflection (`Type.GetType(userString)`, `MakeGenericType` over unseen types) may throw at runtime.
   - Requires `[DynamicallyAccessedMembers]` annotations to preserve members.

3. **Trimming is mandatory** — unused code is removed (see [05-Trimming.md](05-Trimming.md)). Code that relies on reflection over trimmed members breaks.

4. **No `C++/CLI`, limited COM** — use `[GeneratedComInterface]` for COM.

5. **Platform-specific** — you publish per RID (`win-x64`, `linux-arm64`, etc.); no "build once run anywhere."

---

## Why the limitations exist (the runtime reasons)

The restrictions aren't arbitrary. They follow directly from **"no JIT"** and **"whole-program trimming"**:

- **No JIT means no new code at runtime.** Anything that *generates and executes* code needs a compiler at runtime: `Reflection.Emit`, `DynamicMethod`, compiled expression trees, DLR call sites, loading unseen assemblies. These are flagged at build time with **`IL3050`** (`[RequiresDynamicCode]`).
- **Whole-program trimming means reflection must be statically visible.** ILC keeps only what it can *prove* is reachable. A type named by a runtime string is invisible to that analysis:

  ```csharp
  Type? t = Type.GetType(userSuppliedName);   // ILC can't know what 't' will be → the type may be trimmed
  var o = Activator.CreateInstance(t!);        // → null type / MissingMethodException at runtime
  ```

  These patterns produce **`IL2xxx`** trim warnings and are fixed with `[DynamicallyAccessedMembers]` annotations ([05-Trimming.md](05-Trimming.md)), or better, by **source generators**.
- **Generic instantiations must be known at build time.** The JIT normally creates code for `List<SomeStruct>` the first time it's needed. AOT has to pre-generate every instantiation, so `MakeGenericType`/`MakeGenericMethod` over value-type combinations that never appear statically can fail at runtime. Reference-type instantiations share one canonical implementation and usually work.

## What stays the same

The execution model above code generation is **unchanged**:
- **The same GC**: generational, with the same heap behavior. Workstation/Server GC and DATAS configuration still apply, so your allocation patterns behave the same ([09-MemoryPerformance/02-GarbageCollection.md](../09-MemoryPerformance/02-GarbageCollection.md)).
- **The same type system**: method tables, virtual and interface dispatch, generics over reference types.
- **The same BCL**: collections, LINQ, `Span<T>`, async/await, networking, cryptography.
- **The same exceptions and threading**.

So most code "just works". What breaks is the reflection-heavy, runtime-codegen tail, which modern libraries increasingly avoid through source generators.

---

## What works well

- **`[LibraryImport]`** P/Invoke (source-generated marshalling).
- **Source generators** — STJ source-gen, `[GeneratedRegex]`, logging source-gen, `[GeneratedComInterface]`.
- **Statically-known generics**.
- **Most of the BCL** (collections, LINQ, async, networking).
- **ASP.NET Core** minimal APIs (with the AOT-friendly subset).

The recipe for AOT-compatible code: **replace runtime reflection with source generators.** That's why System.Text.Json, regex, logging, configuration binding, options validation and ASP.NET Core minimal APIs all ship source generators:

```csharp
// System.Text.Json source generation: serializers generated at compile time (no reflection)
[JsonSerializable(typeof(Order))]
[JsonSerializable(typeof(List<Order>))]
internal partial class AppJsonContext : JsonSerializerContext { }

var json = JsonSerializer.Serialize(order, AppJsonContext.Default.Order);

// ASP.NET Core: the AOT-friendly host + Request Delegate Generator (on automatically with PublishAot)
var builder = WebApplication.CreateSlimBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.TypeInfoResolverChain.Insert(0, AppJsonContext.Default));
```

`dotnet new webapiaot` scaffolds an AOT-ready minimal API this way (see [15-IO/05-SystemTextJson.md](../15-IO/05-SystemTextJson.md) and [18-AspNetCore/02-MinimalAPIs.md](../18-AspNetCore/02-MinimalAPIs.md)).

**AOT support by stack.** Check each dependency's docs before committing:

| Supported / AOT-friendly | Not supported or limited |
|---|---|
| Console apps, worker services, minimal APIs, gRPC, `HttpClient`, STJ (source-gen), `ILogger`, Options, EF Core (experimental, with precompiled queries), MAUI on Apple platforms | MVC controllers, Razor Pages, Blazor Server, SignalR (limited), WPF, WinForms, reflection-heavy ORMs/mappers, plugin hosts |

---

## Building an AOT app

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <PublishAot>true</PublishAot>
    <InvariantGlobalization>true</InvariantGlobalization>   <!-- optional, smaller -->
    <StackTraceSupport>false</StackTraceSupport>            <!-- optional, smaller -->
  </PropertyGroup>
</Project>
```

```bash
dotnet publish -r linux-x64 -c Release
```

Requirements:
- Platform native toolchain (clang/gcc on Linux, MSVC build tools on Windows, Xcode on macOS).
- A Runtime Identifier (`-r`).

The build emits **trim and AOT warnings** (`IL2xxx`, `IL3xxx`) for code that may not work. Treat them seriously — they predict runtime failures.

---

## AOT warnings

```
IL2026: Using member 'X' which has 'RequiresUnreferencedCodeAttribute'
IL3050: Using member 'Y' which has 'RequiresDynamicCodeAttribute'
```

- **`RequiresUnreferencedCode`** — uses reflection that trimming can break.
- **`RequiresDynamicCode`** — needs runtime codegen (Expression.Compile, MakeGenericType in some cases).

Annotate your own APIs that have these requirements so callers get warned:

```csharp
[RequiresDynamicCode("Uses Expression.Compile")]
public Func<T> BuildFactory<T>() => Expression.Lambda<Func<T>>(...).Compile();
```

---

## Diagnosing what breaks

Enable AOT analyzers even before publishing AOT (catches issues during normal builds):

```xml
<IsAotCompatible>true</IsAotCompatible>   <!-- for libraries: enables AOT/trim analyzers -->
```

For apps, `<PublishAot>true</PublishAot>` enables the analyzers. Fix all `IL2xxx`/`IL3xxx` warnings before relying on the AOT build.

---

## Recent AOT improvements (.NET 10 → .NET 11)

- **.NET 10**: smaller binaries and faster AOT compilation, more of the BCL and ASP.NET Core annotated as AOT-safe, and clearer warnings that point at the offending code. See [Chapter 11 §08 — .NET 10 runtime](../11-ModernFeatures/08-DotNet10Runtime.md).
- **.NET 11**:
  - The **.NET SDK's own CLI host is Native-AOT compiled** by default, so `dotnet` commands start faster.
  - Interface dispatch goes through a **shared helper**, which shrinks code.
  - `Assembly.GetCallingAssembly()` now works under Native AOT.
  - MAUI can opt in to Native AOT (Android support is experimental).

  See [Chapter 11 §10 — .NET 11](../11-ModernFeatures/10-DotNet11.md).

---

## Size comparison (typical "hello world" web API)

| Mode | Size | Startup | Runtime needed |
|---|---|---|---|
| Framework-dependent | ~few hundred KB | ~100-200 ms | Yes (.NET installed) |
| Self-contained | ~70 MB | ~100-200 ms | No |
| Self-contained + trimmed | ~25 MB | ~80 ms | No |
| ReadyToRun (R2R) | larger | faster startup than pure JIT | depends |
| **Native AOT** | **~10-15 MB** | **~10-30 ms** | **No** |

AOT wins on startup and self-contained size. Pure JIT may win peak throughput on long-running servers (more aggressive runtime optimizations like dynamic PGO), so AOT isn't always faster at steady state.

---

## Runtime characteristics: AOT vs JIT

| Aspect | JIT (CoreCLR) | Native AOT |
|---|---|---|
| Startup | warmup (Tier 0 → Tier 1) | **instant**: native code from the first instruction |
| Steady-state peak | **best**: Dynamic PGO re-optimizes hot code with real profiles | good: build-time optimization only |
| Memory footprint | runtime + JIT + heap | **smaller**: no JIT, trimmed |
| Deployment | needs the runtime, or self-contained | **one native file** |
| Reflection / dynamic code | full | limited |
| Adapts to the actual CPU | yes: uses AVX-512 etc. if present | targets a baseline instruction set unless you set `<IlcInstructionSet>` |

## AOT vs JIT throughput

- **Startup**: AOT wins big (no warmup).
- **Steady-state throughput**: JIT can win — Dynamic PGO (.NET 10) re-optimizes hot paths at runtime using real profiles; AOT optimizes at build time only.

So: AOT for short-lived processes (CLI, serverless, frequent restarts). JIT (possibly with R2R) for long-running high-throughput servers where startup is amortized.

---

## Common bugs / gotchas

### Reflection over user-supplied type names

```csharp
Type? t = Type.GetType(configValue);   // ⚠ — t may be null under AOT (type trimmed)
```

The AOT compiler can't see that `configValue` will name a type, so it may trim it. Use source generators or explicitly preserve types.

### Expression.Compile in a dependency

A NuGet package using `Expression.Compile` (older serializers, mappers, validators) doesn't crash under AOT, but it silently falls back to the **expression interpreter**, which can be orders of magnitude slower in hot paths, and it raises `IL3050` warnings. Packages that emit IL with `Reflection.Emit` **do** throw. Check dependencies for AOT compatibility, and prefer source-generated alternatives (Mapperly over AutoMapper, STJ source generation over reflection).

### Assuming every library is AOT-compatible

One dependency that uses `Reflection.Emit`, compiled expressions or runtime assembly loading can break AOT, or make it silently slow. Check that libraries are marked `IsAotCompatible`, and publish a test build early.

### Trying to AOT a desktop UI app

WPF and WinForms aren't supported under Native AOT (they rely on reflection and COM features). Use ReadyToRun for startup gains there ([34-Deployment/06-ReadyToRun.md](../34-Deployment/06-ReadyToRun.md)).

### Ignoring build warnings

`IL2xxx`/`IL3xxx` warnings **predict runtime failures**. Treat them as errors in AOT projects (`<WarningsAsErrors>` for the IL codes, or `<TreatWarningsAsErrors>`).

### Longer builds and per-platform output

AOT compilation is much slower than a normal build and produces one binary per RID. Plan CI for one build per target platform, and don't AOT-publish on every inner-loop build.

### Generic virtual methods / unbounded generics

`MakeGenericType(runtimeType)` over a type combination not seen at compile time can throw. Constrain generics to statically-known instantiations.

### Assuming stack traces

`<StackTraceSupport>false</StackTraceSupport>` (sometimes default for size) removes detailed stack traces. Keep it on if you need diagnostics.

---

## When to use Native AOT

- CLI tools (fast startup, single binary, no install).
- Serverless functions (cold-start sensitive — Lambda, Azure Functions).
- Containers/microservices (small image, fast scale-up).
- Constrained/embedded environments.

When **not** to:
- Apps relying on reflection-heavy frameworks (some ORMs, older DI, plugins).
- Long-running servers where JIT + PGO peak throughput matters more than startup.
- Rapid development (AOT publish is slower than JIT debug builds — develop on JIT, publish AOT).

---

## Summary

- Native AOT compiles to a single self-contained native binary — no JIT, no runtime install.
- Wins: fast startup (~ms), low memory, small size, predictable latency. Great for CLI/serverless/containers.
- Costs: no runtime codegen (`Reflection.Emit`, `Expression.Compile`, `dynamic`), limited reflection, mandatory trimming, per-RID builds.
- The fix for AOT compatibility is **source generators** instead of runtime reflection.
- Heed `IL2xxx`/`IL3xxx` warnings; annotate APIs with `RequiresDynamicCode`/`RequiresUnreferencedCode`.
- JIT + Dynamic PGO may beat AOT on steady-state throughput; AOT wins startup.

→ Next: [05-Trimming.md](05-Trimming.md)
