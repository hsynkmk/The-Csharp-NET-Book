# .NET 10 — Runtime, Libraries & Platform (November 2025, LTS)

> The current **LTS** release (supported until November 2028), shipped with **C# 14** ([07-CSharp14.md](07-CSharp14.md)). The headline runtime work is in the **JIT**: escape analysis and stack allocation, array-interface devirtualization, better code layout and inlining, and AVX10.2. On top of that come post-quantum cryptography, new LINQ joins, file-based apps, and ASP.NET Core/EF Core 10. The newer STS release is .NET 11 ([10-DotNet11.md](10-DotNet11.md)).

The language features get the headlines, but the runtime changes affect performance and memory without any code changes. This file lists what changed in .NET 10 (from the official "What's new in .NET 10" notes) and corrects a few common myths.

---

## JIT: escape analysis and stack allocation

When the JIT can prove that an object **doesn't escape** the method (it isn't stored in a field or static, isn't returned, and isn't captured by something that outlives the call), it can allocate it **on the stack** instead of the GC heap. That means no GC pressure, and the memory is freed when the method returns.

```csharp
static int SumFirst(ReadOnlySpan<int> source)
{
    int[] window = new int[4];          // small fixed-size array that never escapes:
    source[..4].CopyTo(window);         // .NET 10's JIT can place it on the stack
    return window[0] + window[1] + window[2] + window[3];
}
```

What .NET 10 can stack-allocate (per the official notes):
- **small arrays of value types** with a constant length,
- **small arrays of reference types**,
- objects referenced only from **local struct fields**, as long as the struct itself doesn't escape (new in .NET 10: such objects are no longer automatically treated as escaping),
- **delegates** (and their closures) that don't escape, for example a lambda passed to a method that the JIT inlines.

Building on .NET 9, which could already stack-allocate some non-escaping objects and boxes.

**Implications:**
- Idiomatic code gets faster for free. Small temporary arrays and lambdas in hot paths cost less than they used to.
- It's an **optimization, not a guarantee**. Inlining decisions, tiering and code shape all affect it. For allocation-critical code, explicit `stackalloc`/`Span<T>`/`ArrayPool<T>` remain the predictable tools, and BenchmarkDotNet's `[MemoryDiagnoser]` tells you what actually happened.

See [09-MemoryPerformance/11-EscapeAnalysis.md](../09-MemoryPerformance/11-EscapeAnalysis.md).

---

## JIT: code generation improvements

From the official .NET 10 runtime notes:
- **Array interface method devirtualization.** Calls through `IList<T>`/`IEnumerable<T>` on an array can be devirtualized and inlined.
- **Array enumeration de-abstraction.** `foreach` over an array typed as `IEnumerable<T>` gets much closer to a plain `for` loop.
- **Improved code generation for struct arguments.** Fewer copies through memory when structs are passed in registers.
- **Improved loop inversion**, which enables more loop optimizations.
- **Improved code layout.** Basic-block ordering is modelled as an asymmetric Travelling Salesman Problem and solved with a **3-opt** heuristic, so hot paths fall through and cold blocks move out of the way.
- **Inlining improvements**: methods whose return type can be refined after inlining, and better use of profile data.
- **AVX10.2** support for the newest x64 vector instructions.
- **Arm64 write-barrier improvements**, which make GC write barriers cheaper on Arm64.
- **Native AOT type preinitializer improvements**: more static constructors run at build time.

**Dynamic PGO** (tier-0 instrumentation followed by profile-guided recompilation) is **not new**. It has been **on by default since .NET 8**, and each release extends what it can use (for example the inlining work above). See [12-Runtime/02-JIT.md](../12-Runtime/02-JIT.md).

---

## GC: DATAS (no change in .NET 10)

**DATAS** (Dynamically Adapting To Application Sizes) adjusts the number of Server GC heaps and the Gen0 budget to the application's actual live data, instead of reserving per-core heaps up front. It was opt-in in .NET 8 and has been **the Server GC default since .NET 9**. The .NET 10 notes don't list a DATAS change.

```xml
<!-- Only needed to opt OUT (0); 1 is already the default with Server GC -->
<PropertyGroup>
  <GarbageCollectionAdaptationMode>0</GarbageCollectionAdaptationMode>
</PropertyGroup>
```

- **Keep it on** for APIs, microservices and containers. It typically cuts memory substantially for small and medium services.
- **Benchmark both settings** for throughput-critical services with large, steady heaps, where adaptation can cost some throughput.

See [09-MemoryPerformance/02-GarbageCollection.md](../09-MemoryPerformance/02-GarbageCollection.md).

---

## A myth to retire: "async box elision is new in .NET 10"

An `async` method compiles to a **state-machine struct**. If the method **completes synchronously** (for example a cache hit returns before any incomplete `await`), the struct is never boxed and no state machine is allocated on the heap. **That has been true since .NET Core 2.1**, not .NET 10. The remaining allocation on a synchronous fast path is the returned `Task<T>`, unless it's a cached task (`Task.CompletedTask`, small cached `Task<bool>`/`Task<int>` values) or you return **`ValueTask<T>`** ([08-Concurrency/04-ValueTask.md](../08-Concurrency/04-ValueTask.md)). The genuinely new async work is **runtime async** in .NET 11 (preview; [10-DotNet11.md](10-DotNet11.md#runtime-async-preview)).

---

## Libraries highlights

- **Post-quantum cryptography**: ML-KEM (key encapsulation), ML-DSA and SLH-DSA (signatures) in `System.Security.Cryptography`, where the OS crypto library supports them ([14-BCL/04-Cryptography.md](../14-BCL/04-Cryptography.md)).
- **LINQ `LeftJoin` / `RightJoin`**: outer joins without the `GroupJoin` + `SelectMany` + `DefaultIfEmpty` dance. EF Core 10 translates them to SQL. (.NET 11 adds `FullJoin`.) See [06-LINQ/05-StandardOperators.md](../06-LINQ/05-StandardOperators.md).
- **Numeric string ordering**: `CompareOptions.NumericOrdering`, so `"File2" < "File10"` in culture-aware comparisons.
- **System.Text.Json**: options to **disallow duplicate properties** and a stricter preset for untrusted input, plus more source-generation scenarios ([15-IO/05-SystemTextJson.md](../15-IO/05-SystemTextJson.md)).
- **Async ZIP APIs** (`ZipArchive`/`ZipFile` async overloads) and **`WebSocketStream`**, a `Stream` over a WebSocket ([21-NetworkingHttp/09-WebSockets.md](../21-NetworkingHttp/09-WebSockets.md)).
- Continued **`Span`-first** APIs across the BCL, which pair with C# 14's implicit span conversions.

---

## SDK and tooling

- **File-based apps**: `dotnet run app.cs` runs a single C# file with no project. `#:package`, `#:sdk` and `#:property` directives configure it ([00-Introduction/04-FirstProgram.md](../00-Introduction/04-FirstProgram.md)). .NET 11 adds `#:include` for multiple files.
- **`dotnet tool exec` / `dnx`**: run a .NET tool once without installing it.
- **`dotnet test`** can run natively on **Microsoft.Testing.Platform** (opt in through `global.json`) ([31-Testing/01-xUnit.md](../31-Testing/01-xUnit.md)).
- Native shell tab-completion scripts, and container image publishing for console apps (`dotnet publish /t:PublishContainer`) ([34-Deployment/02-Docker.md](../34-Deployment/02-Docker.md)).

---

## ASP.NET Core 10 and EF Core 10 (highlights)

- **Minimal API validation** (`builder.Services.AddValidation()` with DataAnnotations on parameters and DTOs), and **OpenAPI 3.1** generation by default (.NET 11 moves to 3.2) ([18-AspNetCore](../18-AspNetCore/README.md)).
- **Server-Sent Events** results (`TypedResults.ServerSentEvents`), **passkey (WebAuthn)** support in ASP.NET Core Identity, and Blazor state persistence improvements.
- **EF Core 10**: `LeftJoin`/`RightJoin` translation, **named query filters** (several filters per entity, switchable individually), complex types mapped to **JSON**, and SQL Server 2025 **vector** and **JSON** types ([19-EFCore](../19-EFCore/README.md)).

---

## Support: LTS until November 2028

- Even-numbered releases (6, 8, **10**, 12) are **LTS**: 3 years of support.
- Odd-numbered releases (7, 9, **11**) are **STS**: **24 months** since .NET 9 (previously 18).
- .NET 8 (LTS) and .NET 9 (STS) **both reached end of support on November 10, 2026**.

For production projects that upgrade rarely, **.NET 10 is the recommended baseline**. Upgrade to .NET 12 (LTS, November 2027) next, or take .NET 11 if you want C# 15 now and will keep moving.

---

## Migrating from .NET 8 / 9

1. Set `<TargetFramework>net10.0</TargetFramework>` (C# 14 becomes the default language version).
2. Update `Microsoft.*` packages to 10.x.
3. Build with analyzers and **trim/AOT analyzers** on, and fix the new warnings.
4. Watch for C# 14's `field` keyword: a local or parameter named `field` inside a property accessor now means the backing field ([07-CSharp14.md](07-CSharp14.md)).
5. Benchmark your hot paths. Many get faster with no source change, but measure rather than assume.

---

## Summary of .NET 10

- **JIT**: escape analysis with stack allocation of small arrays and delegates, array-interface devirtualization and enumeration de-abstraction, better struct arguments, loop inversion, 3-opt code layout, inlining, AVX10.2, Arm64 write barriers.
- **Not new, despite the myths**: DATAS (Server GC default since .NET 9), Dynamic PGO (default since .NET 8), allocation-free synchronous async completion (since .NET Core 2.1).
- **Libraries**: post-quantum crypto, `LeftJoin`/`RightJoin`, numeric string ordering, stricter STJ options, async ZIP, `WebSocketStream`.
- **SDK**: file-based apps, `dnx`, native Microsoft.Testing.Platform in `dotnet test`.
- **LTS until November 2028**. It's the baseline for production apps. .NET 11 (STS) is the newer release.

→ Next: [09-CSharp15.md](09-CSharp15.md)
