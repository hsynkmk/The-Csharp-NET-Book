# Chapter 00 — Questions

> Drilling questions for everything in Chapter 00. Aim for 80%+ before moving on.

---

## Quick-fire (one-line answers)

**Q1.** What does the acronym CLR stand for?
<details><summary>Answer</summary>

Common Language Runtime.

</details>

**Q2.** What does the acronym BCL stand for?
<details><summary>Answer</summary>

Base Class Library.

</details>

**Q3.** What does the SDK include that the runtime doesn't?
<details><summary>Answer</summary>

The C# compiler (Roslyn), the `dotnet` CLI, project templates, MSBuild, and NuGet client. The runtime only contains what's needed to execute compiled code.

</details>

**Q4.** What is IL?
<details><summary>Answer</summary>

Intermediate Language — the stack-based bytecode the C# compiler produces, executed (after JIT compilation) by the CLR.

</details>

**Q5.** What does the JIT do?
<details><summary>Answer</summary>

The Just-In-Time compiler translates IL to native machine code when a method is first called.

</details>

**Q6.** What does Native AOT skip?
<details><summary>Answer</summary>

The JIT. Native AOT compiles everything to machine code at publish time; no JIT happens at runtime.

</details>

**Q7.** What's the current LTS version of .NET?
<details><summary>Answer</summary>

**.NET 10** (November 2025). It will receive support until November 2028.

</details>

**Q8.** Which versions of .NET are LTS, and how long do they get support?
<details><summary>Answer</summary>

Even-numbered versions (.NET 6, 8, 10) get 3 years of LTS support. Odd-numbered (7, 9, 11) get Standard-Term Support (STS): 24 months since .NET 9 (18 months before). As of November 2026, .NET 10 is the current LTS and .NET 11 the newest STS.

</details>

**Q9.** What's the difference between .NET Framework 4.8 and .NET 10?
<details><summary>Answer</summary>

They're different runtimes. .NET Framework is Windows-only legacy (no new features after 4.8.1). Modern .NET (5+) is cross-platform and actively developed.

</details>

**Q10.** What does `dotnet --info` show?
<details><summary>Answer</summary>

The installed SDK version(s), the OS, all installed runtimes, and tool/global.json info.

</details>

---

## Conceptual

**Q11.** What are the four "big pieces" of the .NET platform stack?
<details><summary>Answer</summary>

Operating system → CLR (runtime) → BCL (base library) → your application. (Frameworks like ASP.NET Core sit between BCL and your app.)

</details>

**Q12.** Explain tiered compilation in your own words.
<details><summary>Answer</summary>

The JIT compiles methods in two passes. Tier 0 is fast and produces unoptimized code so startup is quick. When the runtime detects a method is "hot" (called frequently), it re-compiles to Tier 1 with full optimization. OSR can swap a tier-0 method to tier-1 mid-loop without restarting.

</details>

**Q13.** Why is backwards compatibility so emphasized in C#?
<details><summary>Answer</summary>

Code written 20 years ago should still compile. This forces new features to be additive — usually via contextual keywords, opt-in flags (like NRT), or compiler-version-gated syntax — so existing code never breaks.

</details>

**Q14.** What's `global.json` and when do you use it?
<details><summary>Answer</summary>

A file that pins a specific .NET SDK version (or roll-forward policy) for a folder. Useful when you have multiple SDKs installed and want a particular one for one project.

</details>

**Q15.** Name three pieces a NuGet package can contain.
<details><summary>Answer</summary>

Compiled DLLs, metadata (.nuspec), MSBuild props/targets files, content files, source code, native libraries.

</details>

---

## Comparison

**Q16.** What's the practical difference between "framework-dependent" and "self-contained" publish?
<details><summary>Answer</summary>

Framework-dependent: small output (your DLLs only); target machine must have the .NET runtime installed. Self-contained: the runtime is bundled; runs on any matching OS without a separate install, but the output is much larger (~70MB+).

</details>

**Q17.** When would you choose Native AOT over JIT?
<details><summary>Answer</summary>

Fast startup (CLI tools, serverless), smaller deployment, deterministic memory use, and contexts that disallow dynamic code generation (some embedded scenarios). Trade-offs: no reflection emit, no dynamic loading, more setup work for reflection.

</details>

**Q18.** When would you target `netstandard2.0` instead of `net10.0`?
<details><summary>Answer</summary>

When building a library that needs to run on both .NET Framework and modern .NET. netstandard is a common API surface they both implement. New code rarely needs it — most libraries target net8.0 or net10.0 directly today.

</details>

**Q19.** What's the difference between `dotnet build` and `dotnet publish`?
<details><summary>Answer</summary>

`build` produces a debug-ready binary in `bin/`. `publish` produces a deploy-ready output: optimized, sometimes self-contained, optionally single-file or AOT.

</details>

**Q20.** What's the difference between `Microsoft.NET.Sdk` and `Microsoft.NET.Sdk.Web`?
<details><summary>Answer</summary>

Different MSBuild SDKs. `.Web` adds defaults for ASP.NET Core projects: implicit usings for AspNetCore namespaces, package references to the shared framework, content folders (wwwroot), etc.

</details>

---

## Three ways to write Main

**Q21.** Write the same "Hello, World" program three different ways: classic Main, top-level statements, and a file-based app.
<details><summary>Answer</summary>

Classic Main:
```csharp
using System;
namespace HelloApp {
    public class Program {
        public static void Main(string[] args) {
            Console.WriteLine("Hello, World!");
        }
    }
}
```

Top-level statements (C# 9+):
```csharp
Console.WriteLine("Hello, World!");
```

File-based app (C# 14+), saved as `hello.cs`, run via `dotnet run hello.cs`:
```csharp
Console.WriteLine("Hello, World!");
```

(The contents of the file-based and top-level versions are identical — the difference is whether a `.csproj` exists.)
</details>

**Q22.** What are all the valid `Main` signatures?
<details><summary>Answer</summary>

```csharp
static void Main()
static void Main(string[] args)
static int Main()
static int Main(string[] args)
static async Task Main()
static async Task Main(string[] args)
static async Task<int> Main()
static async Task<int> Main(string[] args)
```
</details>

**Q23.** Can you have multiple files with top-level statements in one project?
<details><summary>Answer</summary>

No — only one file per project. Other files use regular classes.

</details>

---

## csproj

**Q24.** What property in the csproj controls Nullable Reference Types? What values can it take?
<details><summary>Answer</summary>

`<Nullable>`. Values: `enable` (NRT on), `disable` (NRT off, pre-C# 8 behavior), `annotations` (honor `?` but don't emit warnings), `warnings` (emit warnings but ignore annotations).

</details>

**Q25.** What does `<ImplicitUsings>enable</ImplicitUsings>` do?
<details><summary>Answer</summary>

The SDK adds a default set of `using` directives (System, System.IO, System.Linq, System.Collections.Generic, System.Threading.Tasks, etc.) to every file in the project, so you don't have to type them.

</details>

**Q26.** How do you add a NuGet package to a project from the command line?
<details><summary>Answer</summary>

`dotnet add package PackageName` (optionally `--version 1.2.3`). This edits the csproj and runs restore.

</details>

**Q27.** What's `Directory.Build.props`?
<details><summary>Answer</summary>

A file at (or above) project level that's auto-imported into every csproj in the subtree. Used to share common properties and items across many projects in one repo.

</details>

**Q28.** What's the purpose of Central Package Management?
<details><summary>Answer</summary>

To declare NuGet package *versions* in one central file (`Directory.Packages.props`) so individual csproj files don't need version numbers. Avoids drift across projects when updating.

</details>

---

## Tooling

**Q29.** What's the `dotnet-counters` global tool used for?
<details><summary>Answer</summary>

Live performance counters from a running .NET process: GC stats, exceptions, lock contention, thread-pool queue length, etc. Great first-line diagnostic.

</details>

**Q30.** What's the difference between the C# extension and C# Dev Kit in VS Code?
<details><summary>Answer</summary>

"C# extension" is the base Roslyn-powered language server. "C# Dev Kit" is the higher-level toolset (solution explorer, test runner, AI features) that builds on top of it. Installing Dev Kit pulls in both.

</details>

**Q31.** What's the recommended way to install the .NET 10 SDK on Linux?
<details><summary>Answer</summary>

Use the official Microsoft package feed: `wget` the `packages-microsoft-prod.deb` (Ubuntu/Debian) and `apt install dotnet-sdk-10.0`. On Fedora: `dnf install dotnet-sdk-10.0`.

</details>

---

## Identifying problems

**Q32.** A coworker says "I installed .NET 10 SDK but `dotnet --version` still says 8.0". What are the likely causes?
<details><summary>Answer</summary>

(1) They restarted the wrong terminal; PATH wasn't refreshed. (2) A `global.json` in the folder pins to 8.0. (3) Multiple SDKs are installed and an older one is being picked due to PATH order. Run `dotnet --list-sdks` to see all installed, and `where dotnet` / `which dotnet` to see which is being used.

</details>

**Q33.** Why does `dotnet new console` produce different `Program.cs` content than it did 5 years ago?
<details><summary>Answer</summary>

The default template was updated to use top-level statements (C# 9+). You can still opt into the classic style with `dotnet new console --use-program-main`.

</details>

**Q34.** Why might `dotnet run hello.cs` not work?
<details><summary>Answer</summary>

File-based apps are a C# 14 / .NET 10 feature (Nov 2025). On older SDKs the command fails. Check with `dotnet --version`.

</details>

---

## Open-ended

**Q35.** Explain in one paragraph why a managed runtime (like the CLR) trades some performance for safety.
<details><summary>Sample answer</summary>

A managed runtime garbage-collects memory automatically, checks array bounds, type-safety enforces, and provides exception unwinding. Each of those checks costs a few CPU cycles compared to raw C, but eliminates entire categories of bugs (use-after-free, buffer overruns, type confusion) that produce security vulnerabilities and crashes. Modern JITs claw back most of the gap by optimizing hot paths, eliminating redundant checks, and inlining aggressively, leaving the safety benefits dominant for the vast majority of applications.

</details>

**Q36.** A junior on your team asks "what's the difference between .NET, .NET Core, and .NET Framework?" Give them a 30-second answer.
<details><summary>Sample answer</summary>

".NET Framework is the original Windows-only platform from 2002 — version 4.8 is the last one and it's not getting new features. .NET Core was the cross-platform rewrite that started in 2016. In 2020 Microsoft dropped 'Core' from the name; now there's just '.NET'. The current version is .NET 10, it runs everywhere, and it's the one you should use for all new code."

</details>

---

## The .NET platform

**Q37.** What's the difference between .NET and C#?
<details><summary>Answer</summary>

.NET is a **platform** — runtime (CLR), standard library (BCL), frameworks, and tooling. C# is a **language** that compiles to IL targeting that platform (F# and VB also target it). This book covers both.

</details>

**Q38.** What is IL and why does it exist?
<details><summary>Answer</summary>

Intermediate Language — the CPU-independent bytecode the C# compiler produces. The runtime JIT-compiles IL to native code at runtime (or AOT-compiles it ahead of time). IL enables cross-platform portability and cross-language interop (C#/F#/VB all compile to the same IL and share types).

</details>

**Q39.** What does "managed code" mean?
<details><summary>Answer</summary>

Code that runs under the runtime's supervision, which provides automatic memory management (GC), type safety, cross-language interop, and portability. Contrast with unmanaged (native C/C++) code where you manage memory manually. C# is managed by default; it can call unmanaged code via P/Invoke.

</details>

**Q40.** What are the four layers of the platform?
<details><summary>Answer</summary>

1. **Runtime (CLR)** — JIT/AOT, GC, type system. 2. **BCL** — the standard library (`System.*`). 3. **Frameworks** — ASP.NET Core, EF Core, Blazor, etc. 4. **SDK/tooling** — Roslyn, MSBuild, the `dotnet` CLI, NuGet, templates.

</details>

**Q41.** .NET Framework vs .NET Core vs modern .NET?
<details><summary>Answer</summary>

**.NET Framework** (2002–2019) was Windows-only and closed; final version 4.8, maintenance-only. **.NET Core** (2016–2019) was the cross-platform, open-source rewrite. **Modern .NET** (5+, 2020 onward) unified them into one platform ("just .NET"), one release each November.

</details>

**Q42.** Should you start a new project on .NET Framework 4.8?
<details><summary>Answer</summary>

No. It's the final Framework version, supported for security but receiving no new features. Start new projects on the latest LTS (.NET 10) and migrate legacy Framework apps when feasible.

</details>

**Q43.** What is the LTS/STS cadence?
<details><summary>Answer</summary>

A major release every November. **Even versions (6, 8, 10) are LTS** (~3 years of support); **odd versions (7, 9, 11) are STS** (24 months since .NET 9). Target the latest LTS for production — .NET 10 today (supported to November 2028).

</details>

**Q44.** What was .NET Standard and is it still relevant?
<details><summary>Answer</summary>

A *specification* of a common API surface that Framework, Core, Mono, and Xamarin all implemented, so one library (`netstandard2.0`) could run everywhere during the split era. Now mostly legacy — target `net10.0` directly for modern-only code, or `netstandard2.0` when a library must still support .NET Framework consumers.

</details>

**Q45.** Name the three runtimes and what each is for.
<details><summary>Answer</summary>

**CoreCLR** — the default, JIT-based runtime for server/desktop/cloud. **Mono** — portable runtime for mobile (MAUI), Blazor WebAssembly, and games. **Native AOT** — compiles the whole app to a native binary for fast cold start and small footprint (CLI, serverless, containers).

</details>

**Q46.** How does CoreCLR execute code?
<details><summary>Answer</summary>

It loads IL and JIT-compiles methods on first call, using **tiered compilation** (Tier 0 fast/unoptimized → Tier 1 optimized for hot methods) and **Dynamic PGO** (re-optimizes based on runtime profiles). Memory is managed by a generational, concurrent GC.

</details>

**Q47.** Why does iOS use Mono with AOT?
<details><summary>Answer</summary>

iOS forbids JIT compilation (no runtime code generation allowed). Mono compiles ahead-of-time on that platform so MAUI apps can run without a JIT.

</details>

**Q48.** What are Native AOT's main trade-offs?
<details><summary>Answer</summary>

**Gains**: instant startup, low memory, small self-contained binary, no runtime install, predictable latency. **Costs**: no runtime codegen (`Reflection.Emit`, `Expression.Compile`, `dynamic`), limited reflection, mandatory trimming, per-platform builds, and possibly lower steady-state throughput than CoreCLR's JIT+PGO.

</details>

**Q49.** Which runtime wins for a long-running high-throughput server?
<details><summary>Answer</summary>

CoreCLR — its JIT plus Dynamic PGO keeps re-optimizing hot paths at runtime, often beating AOT's build-time-only optimization once startup is amortized. Native AOT wins for short-lived/serverless workloads where cold start dominates.

</details>

**Q50.** SDK vs runtime — which do you install?
<details><summary>Answer</summary>

Developers install the **SDK** (it includes the runtime plus compilers, MSBuild, CLI, templates) to *build*. End users / servers install just the **runtime** to *run* (or you bundle it via self-contained publish).

</details>

**Q51.** What are the three runtime families?
<details><summary>Answer</summary>

**.NET Runtime** (`Microsoft.NETCore.App`) for console/services, **ASP.NET Core Runtime** (`Microsoft.AspNetCore.App`) which adds the web stack, and **.NET Desktop Runtime** (`Microsoft.WindowsDesktop.App`) which adds WPF/WinForms. Check with `dotnet --list-runtimes`.

</details>

**Q52.** What does `global.json` do?
<details><summary>Answer</summary>

Pins the SDK version for a repo so the whole team and CI build with the same SDK (`{"sdk":{"version":"10.0.100","rollForward":"latestFeature"}}`). Without it, the latest installed SDK is used.

</details>

**Q53.** How do multiple .NET versions coexist?
<details><summary>Answer</summary>

Side-by-side: SDKs and runtimes install in version-named subfolders under the dotnet directory. Each app resolves the runtime version it targets — no machine-wide single version, avoiding the old Framework "DLL hell."

</details>

**Q54.** What is the Generic Host and why does it matter?
<details><summary>Answer</summary>

The shared application backbone that wires up dependency injection, configuration, logging, and lifetime — used by web *and* non-web apps. It's why DI/config/logging work the same everywhere in modern .NET (Chapter 17).

</details>

**Q55.** What is .NET Aspire?
<details><summary>Answer</summary>

A cloud-native orchestration model: you describe a multi-service app (API + worker + database + cache) in C#, and get service discovery, telemetry, a live dashboard, and consistent deployment. It composes the other building blocks (DI, observability, resilience, data) into one runnable system (Chapter 33).

</details>

**Q56.** When would you use Dapper instead of EF Core?
<details><summary>Answer</summary>

When you want fine-grained SQL control with minimal mapping overhead and maximum query performance, and don't need EF Core's change tracking, migrations, and LINQ-to-SQL translation. Dapper is a thin micro-ORM over ADO.NET; EF Core is a full-featured ORM (Chapters 05–06).

</details>

**Q57.** Why was .NET rewritten as Core?
<details><summary>Answer</summary>

The original Framework was Windows-only (blocking cloud/Linux/containers), installed machine-wide (version conflicts), closed source, and slow to release. The rewrite delivered cross-platform support, side-by-side/self-contained deployment, open source, big performance gains, and a yearly cadence.

</details>

**Q58.** What is a `dotnet workload`?
<details><summary>Answer</summary>

An optional add-on to the base SDK for specific targets (MAUI, WebAssembly tooling, Android/iOS). Keeps the base SDK small; install what you need with `dotnet workload install maui`, etc.

</details>

---

→ [Coding.md](Coding.md) — hands-on problems
