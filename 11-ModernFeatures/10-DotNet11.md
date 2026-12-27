# .NET 11 (November 2026)

> The newest release, shipped at .NET Conf on **November 10, 2026**, together with **C# 15** ([09-CSharp15.md](09-CSharp15.md)). It's an **STS** release. Highlights: union-type support across the stack, **runtime async** (preview), a higher **x64 hardware baseline**, new **Process**, **Zstandard** and **stream adapter** APIs, `FullJoin` in LINQ, a Native-AOT-compiled SDK CLI, **OpenAPI 3.2** by default in ASP.NET Core, big EF Core and Blazor updates, and **CoreCLR as the MAUI runtime**.

This file is the release overview. Each item also appears in the topic chapter where it belongs (linked below), so the book stays organized by subject rather than by release.

---

## Support policy: STS vs LTS

| Release | Type | Released | Supported until |
|---|---|---|---|
| .NET 8 | LTS | Nov 2023 | **ended Nov 10, 2026** |
| .NET 9 | STS | Nov 2024 | **ended Nov 10, 2026** |
| .NET 10 | **LTS** (3 years) | Nov 2025 | Nov 2028 |
| **.NET 11** | **STS** (2 years) | Nov 2026 | ~Nov 2028 |

- Even-numbered releases are **LTS** (36 months). Odd-numbered releases are **STS**, which has been 24 months since .NET 9 (it used to be 18). Quality and servicing are identical; only the length differs.
- **Choosing**: production apps that upgrade rarely should stay on **.NET 10 LTS**. Teams that upgrade every year can take .NET 11 for C# 15 and the new APIs, then move to .NET 12 (LTS) in November 2027.
- Anything still on **.NET 8 or 9 is now out of support**: no security patches. Upgrade to 10 or 11. See [00-Introduction/07-DotNetHistory.md](../00-Introduction/07-DotNetHistory.md).

---

## Breaking changes to know first

| Change | Impact |
|---|---|
| **x64 baseline raised to x86-64-v2** (Windows, Linux, macOS). ReadyToRun code targets **x86-64-v3** on Windows/Linux. Windows Arm64 requires **LSE** atomics. | The runtime **won't start** on very old x64 CPUs (pre-2009-ish, without SSE4.2/POPCNT): *"The current CPU is missing one or more of the baseline instruction sets."* Check old VMs and emulators. Linux Arm64 and Apple M1 are unchanged. |
| **OpenAPI 3.2** is the default for generated documents (`Microsoft.OpenApi` 3.x) | Tools that only understand OpenAPI 3.0/3.1 may break. Pin with `OpenApiSpecVersion.OpenApi3_1`. |
| EF Core: `UseSqlServer` defaults to **compatibility level 160** | Generated SQL may change. Set `UseCompatibilityLevel(...)` explicitly. |
| EF Core Cosmos: transactional batches on by default; **System.Text.Json** replaces Newtonsoft; `__jObject` removed | Code relying on the raw JSON object breaks. |
| Blazor: `Virtualize.OverscanCount` default **3 → 15**; WASM dev server replaced by **`Microsoft.AspNetCore.Components.Gateway`** | Rendering-count assumptions; remove `inspectUri` from `launchSettings.json`. |
| MAUI: `Microsoft.Maui.Controls.Compatibility` no longer ships | Port remaining Xamarin.Forms-compat renderers. |
| iOS/tvOS on CoreCLR: advisory file locking **disabled by default** | Restore with `DOTNET_SYSTEM_IO_DISABLEFILELOCKING=0` if you rely on it. |

---

## Runtime

### Runtime async (preview)

Since C# 5, the **compiler** turned every `async` method into a generated state-machine class ([08-Concurrency/02-AsyncAwaitFundamentals.md](../08-Concurrency/02-AsyncAwaitFundamentals.md)). **Runtime async** moves that job into the **runtime/JIT**: methods are compiled with native suspension and resumption support, and no compiler-generated state machine is emitted. In .NET 11 the core libraries themselves are compiled this way.

```xml
<!-- Opt in (preview in .NET 11; net11.0 projects no longer need EnablePreviewFeatures for it) -->
<PropertyGroup>
  <Features>runtime-async=on</Features>
</PropertyGroup>

<!-- Opt out of runtime-async code paths -->
<PropertyGroup>
  <UseRuntimeAsync>false</UseRuntimeAsync>
</PropertyGroup>
```

What changes for you:
- **Your C# doesn't change.** `async`/`await` semantics are the same.
- **Much cleaner live stack traces.** Debugger and `Environment.StackTrace` views drop the state-machine frames (the official example goes from 13 frames to 5). Exception stack traces already looked the same.
- **Performance work in the JIT**: tail-merged suspension points, cached continuations, tiered async compilation, `Task`/`ValueTask` factory intrinsics, tail-await optimizations, and skipping `ExecutionContext` capture when there's nothing to restore.
- It works with **Native AOT and ReadyToRun**, and breakpoints bind correctly inside runtime-async methods.
- The old `DOTNET_RuntimeAsync` / `UNSUPPORTED_RuntimeAsync` environment variables were **removed**.

Status: **preview**. Treat it as an experiment for now, and measure before relying on it. Wider default use is expected in a later release.

### JIT and code generation

- More **bounds-check elimination** and **devirtualization of generic virtual methods**.
- **Constant folding** for `string.Equals` and `SequenceEqual` with constant inputs.
- Hardware **FP16** for `Half` where the CPU supports it, and new intrinsics such as `AvxVnni.V512`.
- **ReadyToRun** now pre-specializes `Comparer<T>.Default` and `EqualityComparer<T>.Default` (the official notes cite up to 20× faster startup paths).
- Native AOT: interface dispatch through a shared helper (smaller code); `Assembly.GetCallingAssembly()` works.

See [12-Runtime/02-JIT.md](../12-Runtime/02-JIT.md) and [16-InteropAOT/04-NativeAOT.md](../16-InteropAOT/04-NativeAOT.md).

### GC and platform

There's no headline GC feature in .NET 11. The changes are a fix for machines with **multiple CPU groups** on Windows, and support for **more than 1024 logical processors**. DATAS remains the Server GC default ([09-MemoryPerformance/02-GarbageCollection.md](../09-MemoryPerformance/02-GarbageCollection.md)).

### Diagnostics

**In-process crash reports** on Linux and macOS: set `DOTNET_EnableCrashReport=1` (or `DOTNET_EnableCrashReportOnly=1`) to get a JSON crash report with managed stacks when the process dies ([32-Performance/05-DotnetDump.md](../32-Performance/05-DotnetDump.md)).

---

## Libraries (BCL)

### Process: a modern API at last

```csharp
// Run a command and capture its output in one call
var result = await Process.RunAndCaptureTextAsync("git", ["status", "--porcelain"]);
Console.WriteLine($"{result.ExitStatus.ExitCode}: {result.StandardOutput}");

// Stream output line by line (an instance method: both streams must be redirected)
var start = new ProcessStartInfo("dotnet", ["--list-sdks"]) {
    RedirectStandardOutput = true, RedirectStandardError = true
};
using var process = Process.Start(start)!;
await foreach (var line in process.ReadAllLinesAsync())
    Console.WriteLine(line.StandardError ? $"ERR {line.Content}" : line.Content);
```

New static methods: `Run`, `RunAsync`, `RunAndCaptureText`, `RunAndCaptureTextAsync` and `StartAndForget`. New instance methods: `ReadAllText`, `ReadAllLines`, `WaitForExitStatus` (each with an `Async` version) and `Signal(PosixSignal)`. `ProcessStartInfo` gains `KillOnParentExit`, `StartDetached`, `StartSuspended` and `InheritedHandles`. They replace the classic, deadlock-prone pattern of redirecting stdout/stderr and reading them in the wrong order. See [14-BCL/03-Diagnostics.md](../14-BCL/03-Diagnostics.md).

### Compression and streams

- **Zstandard**: `ZstandardStream` and `ZstandardEncoder` in `System.IO.Compression`, and `ZstandardCompressedContent` for `HttpClient`. Zstd usually beats gzip on speed at a similar or better ratio.
- **Stream adapters**: `ReadOnlyMemoryStream`, `WritableMemoryStream`, `ReadOnlySequenceStream` and `StringStream` wrap memory, sequences and strings as `Stream`s without copying into a `MemoryStream`.

See [15-IO/02-Streams.md](../15-IO/02-Streams.md).

### System.Text.Json

- **C# union support**: serialize and deserialize `union` types (F# unions are supported through reflection only).
- **JSON Lines**: `SerializeAsyncEnumerable(..., topLevelValues: true)` writes one JSON value per line, which suits logs, exports and streaming APIs.
- **`InferClosedTypePolymorphism`**: polymorphic serialization of a `closed` hierarchy without listing every `[JsonDerivedType]` by hand.
- `GetTypeInfo<T>()` / `TryGetTypeInfo<T>()` for typed metadata access.

See [15-IO/05-SystemTextJson.md](../15-IO/05-SystemTextJson.md).

### LINQ

`Enumerable.FullJoin` (full outer join) completes the `LeftJoin`/`RightJoin` operators added in .NET 10. EF Core 11 translates it to SQL `FULL JOIN`. See [06-LINQ/05-StandardOperators.md](../06-LINQ/05-StandardOperators.md).

### Text and encoding

`Rune` overloads on `String` methods, `StringBuilder` chunk APIs, new `Base64` overloads that encode/decode directly between chars and UTF-8, `Utf8.IndexOfInvalidSubsequence` and `Utf16.IsValid`.

### Experimental APIs (`[Experimental]`, need to be suppressed explicitly)

`TlsContext`/`TlsSession` (`SYSLIB5007`), `CompositeMLKem` (`SYSLIB5006`, post-quantum hybrid key encapsulation), and `Hpke` (`SYSLIB5009`, Hybrid Public Key Encryption). See [14-BCL/04-Cryptography.md](../14-BCL/04-Cryptography.md).

---

## SDK and tooling

- The **`dotnet` CLI host is Native-AOT compiled** by default, so commands start faster. The **MSBuild server** stays warm by default.
- **File-based apps** gain `#:include` to pull in other files ([00-Introduction/04-FirstProgram.md](../00-Introduction/04-FirstProgram.md)).
- **`dotnet test`**: run-level **timeouts** and **failure limits** (stop after N failures) ([31-Testing](../31-Testing/README.md)).
- **NuGet**: a **minimum package publication age** setting, so brand-new versions are refused until they've been public for a while. That's a supply-chain safety net ([30-BuildTooling/03-NuGet.md](../30-BuildTooling/03-NuGet.md)).
- Solution filters are editable from the CLI. `dotnet watch` integrates with **Aspire** app hosts. `dotnet new mcpserver` is bundled (Model Context Protocol servers). `dotnetup` (toolchain manager) is in **preview**.

---

## ASP.NET Core 11

- **Unions** in Minimal API and MVC **JSON bodies**, described as `anyOf` in OpenAPI. They're **not** supported for route, query, header or form binding.
- **Async validation** for Minimal APIs (`AsyncValidationAttribute`, `IAsyncValidatableObject`, wired up with `AddValidation()`). It arrived during the .NET 11 previews; check the release notes for its final status before relying on it ([18-AspNetCore/08-Validation.md](../18-AspNetCore/08-Validation.md)).
- **OpenAPI 3.2 by default** (breaking; see above) ([18-AspNetCore/10-OpenAPI.md](../18-AspNetCore/10-OpenAPI.md)).
- **SignalR authentication refresh**: refresh an expiring token on a live connection (`WithAuthenticationRefresh`, `RefreshAuthenticationAsync`) ([21-NetworkingHttp/08-SignalR.md](../21-NetworkingHttp/08-SignalR.md)).
- **Experimental**: Device Bound Session Credentials (`AddDeviceBoundSession(...)`) and `Microsoft.AspNetCore.Components.AI` chat components.

### Blazor

`CacheView` (output-cache a component subtree, with `VaryByQuery` and `ExpiresAfter`), `[SupplyParameterFromTempData]` and `[SupplyParameterFromSession]`, `NavigationOptions.RelativeToCurrentUri`, `EnvironmentView`, `IHostedService` in WebAssembly, browser options (`WithBrowserOptions`), **opt-in automatic circuit pause** for idle Blazor Server circuits, QuickGrid URL-based paging and sorting with `OnRowClick`, and the new **Gateway** dev server. See [27-Blazor](../27-Blazor/README.md).

---

## EF Core 11

- **Complex types and JSON columns on TPT/TPC** inheritance; lambda chaining into nested properties; indexes on nested paths.
- **LINQ**: `FullJoin` → `FULL JOIN`; `MaxByAsync` / `MinByAsync`.
- **Functions**: `EF.Functions.JsonPathExists`, `JsonContains` (SQL Server needs compatibility level 170), `DateTrunc`.
- **SQL Server full-text** configuration (`HasFullTextCatalog`, `HasFullTextIndex`, `FreeTextTable`, `ContainsTable`); temporal period columns mapped to CLR properties.
- **Vector search** on SQL Server (**experimental**): `HasVectorIndex`, `VectorSearch()`. Vector properties are no longer loaded by default.
- **Migrations tooling**: `dotnet ef database update --add`, `.config/dotnet-ef.json`, `--context "*"`, `ExcludeForeignKeyFromMigrations()`.
- SQLite: ordered `group_concat`, `UInt128` parameters. Cosmos: STJ serializer, transactional batches, bulk execution.

See [19-EFCore](../19-EFCore/README.md).

---

## Client and desktop

- **.NET MAUI**: **CoreCLR is the default runtime on every platform** (Mono retired for MAUI; Apple platforms without JIT use precompiled code plus an interpreter). XAML Hot Reload is in preview and on by default in Debug, XAML namespaces are implicit, `CollectionView2` is the Windows default, and Native AOT is opt-in (experimental on Android). See [28-MAUI](../28-MAUI/README.md).
- **WinForms**: opt-in **modern visual styles**, reaction to system visual and accessibility settings, deferred form reveal, and paint suspension during bulk updates. **WPF**: reliability fixes. See [29-Desktop](../29-Desktop/README.md).
- **Azure Functions** supports .NET 11 in the **isolated worker model only** ([35-Azure/03-Functions.md](../35-Azure/03-Functions.md)).

---

## Upgrading from .NET 10

1. Install the .NET 11 SDK, set `<TargetFramework>net11.0</TargetFramework>`, and update `global.json` if you pin the SDK.
2. **Check your hardware baseline** (old x64 VMs and CI agents) before rolling out.
3. Update packages: `Microsoft.AspNetCore.*`, `Microsoft.EntityFrameworkCore.*` and `Microsoft.Extensions.*` to 11.x.
4. Read the breaking-change table above. OpenAPI 3.2, the EF SQL Server compatibility level, and the Blazor dev server are the common surprises.
5. Optionally adopt C# 15 features ([09-CSharp15.md](09-CSharp15.md)) and **try** runtime async in a branch with benchmarks.
6. Decide on support: if you need 3-year support, **stay on .NET 10 LTS** and plan for .NET 12 (LTS, November 2027).

---

## Summary

- **.NET 11** (Nov 10 2026) is an **STS** release (24 months). **.NET 10 is the LTS**. .NET 8 and 9 reached end of support the same day.
- **Breaking**: x86-64-v2 minimum CPU, OpenAPI 3.2 default, EF SQL Server compatibility level 160 default, Cosmos and Blazor changes.
- **Runtime async** (preview) moves async state machines into the runtime: same C#, cleaner stacks, JIT optimizations.
- **Libraries**: modern **Process** APIs, **Zstandard**, stream adapters, STJ **unions**/JSON Lines/closed-type polymorphism, LINQ **`FullJoin`**, Rune/Base64/UTF APIs. Experimental TLS, HPKE and composite ML-KEM.
- **Tooling**: AOT-compiled CLI, `dotnet test` timeouts and failure limits, NuGet minimum package age, `#:include`.
- **Frameworks**: ASP.NET Core unions and OpenAPI 3.2, Blazor `CacheView` and circuit pause, EF Core JSON/complex types on TPT/TPC plus full-text and vector search, MAUI on **CoreCLR**, WinForms visual styles.

→ Back to [Chapter 11 README](README.md)
