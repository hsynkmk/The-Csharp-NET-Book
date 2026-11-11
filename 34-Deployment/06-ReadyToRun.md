# ReadyToRun

## What it is

**ReadyToRun (R2R)** precompiles your app's IL to **native code ahead of time** and ships it **alongside the IL** — so startup does far less JIT work, while the runtime keeps full JIT/reflection/dynamic capabilities. It's the **middle ground** between pure IL (small, but JIT-warms-up at startup — [Ch12 §02](../12-Runtime/02-JIT.md)) and Native AOT (fastest startup, but heavy restrictions — [04-NativeAOT.md](../16-InteropAOT/04-NativeAOT.md)). R2R buys **faster startup with no compatibility cost**, making it the safe choice when you want quicker boot but can't (or won't) meet AOT's constraints — including reflection-heavy apps and UI frameworks ([Ch29 §07](../29-Desktop/07-Packaging.md)).

```bash
dotnet publish -c Release -r linux-x64 -p:PublishReadyToRun=true
```

```xml
<PropertyGroup>
  <PublishReadyToRun>true</PublishReadyToRun>
</PropertyGroup>
```

## Why it exists

JIT compilation at startup costs real time: every method runs through the JIT the first time it's called. For apps where startup matters (CLI tools, desktop apps, serverless, frequently scaled containers), that cost is visible to users. Native AOT removes it but restricts reflection and dynamic code. **ReadyToRun** is the compromise: precompiled native code ships *alongside* the IL, so startup skips most JIT work while the app keeps full JIT and reflection capabilities.

---

## How R2R works

Normally, the JIT compiles IL methods to native code **on first call** at runtime — fast steady-state, but a startup cost (warmup) as hot methods get compiled and re-optimized ([Ch12 §02](../12-Runtime/02-JIT.md)). R2R does much of that compilation **at publish time**, embedding native code into the assemblies. At runtime:

- Methods that have R2R native code **run immediately** — no JIT needed on startup, so the app reaches working speed faster.
- The **IL is still present**, and the JIT can still **re-optimize hot methods** at runtime (tiered compilation upgrades R2R "tier-0-ish" code to fully optimized "tier-1" — [Ch12 §02](../12-Runtime/02-JIT.md)) and JIT anything not precompiled.

So R2R is **not** "no JIT" — it's "less JIT at startup." You keep the JIT (and thus reflection, dynamic code, runtime optimization), you just pay less startup tax.

---

## R2R vs AOT vs IL — the spectrum

| | IL only (default) | **ReadyToRun** | Native AOT |
|---|---|---|---|
| Startup | slow (full JIT warmup) | **fast** (precompiled) | fastest (no JIT) |
| Steady-state perf | best (full JIT/PGO) | best (JIT re-optimizes) | good (no runtime re-opt) |
| Size | smallest | **larger** (IL + native) | small (native only) |
| Runtime needed | yes (FDD) | yes (FDD) | no (self-contained) |
| Reflection/dynamic | ✅ full | ✅ **full** | ❌ restricted |
| UI frameworks | ✅ | ✅ | ❌ |
| Compatibility cost | none | **none** | high |

The key column is the last few rows: **R2R keeps full compatibility** (reflection, dynamic, UI, all libraries) — unlike AOT. That's its whole selling point: a startup win you can apply to *almost any* app without code changes.

---

## When to use R2R

- **Apps that need faster startup but can't go AOT** — reflection-heavy services, MVC apps, anything using libraries that aren't AOT-compatible.
- **Desktop UI** (WPF/WinUI) — AOT isn't supported, but R2R speeds launch ([Ch29 §07](../29-Desktop/07-Packaging.md)).
- **Containers/serverless** where cold start matters but AOT's constraints are too limiting.
- **Large existing apps** where resolving every trim/AOT warning isn't worth it — R2R needs no such work.

R2R is the **low-risk** startup optimization: turn it on, get faster boot, keep everything working. The cost is a **larger artifact** (it carries both native code and IL) and slightly longer publish — usually an easy trade.

---

## Combining with other options

R2R composes with publish modes ([01-PublishModes.md](01-PublishModes.md)):

```bash
# Self-contained + R2R for a no-runtime-dependency, fast-startup app:
dotnet publish -c Release -r linux-x64 --self-contained -p:PublishReadyToRun=true
```

It's commonly used with **framework-dependent** (container base image with the runtime) or **self-contained** publishes. Note R2R requires a **RID** (it produces platform-specific native code, like AOT/self-contained). You typically *don't* combine R2R with AOT (AOT already compiles natively); R2R is the alternative to AOT, not an addition.

---

## Options and variants

```xml
<PropertyGroup>
  <RuntimeIdentifier>linux-x64</RuntimeIdentifier>          <!-- R2R code is RID-specific -->
  <PublishReadyToRun>true</PublishReadyToRun>
  <PublishReadyToRunComposite>true</PublishReadyToRunComposite>   <!-- optional: one composite image incl. the framework (self-contained) -->
  <PublishReadyToRunEmitSymbols>true</PublishReadyToRunEmitSymbols> <!-- symbols for profiling R2R code -->
</PropertyGroup>
```

- **Composite R2R** compiles your app *and* the framework together (self-contained deployments), which enables cross-assembly inlining and improves startup further, at the cost of size.
- **Partial R2R**: you can exclude assemblies, or (advanced) use profile-guided lists so that only startup-relevant methods are precompiled, keeping the size growth small.
- **The framework itself is shipped R2R-compiled**, so even plain IL apps start faster than they would with a fully JIT-compiled BCL.

## How it interacts with tiered compilation and PGO

R2R code is treated like **tier-0 code**: good enough to start fast, but not fully optimized, because it's compiled without knowledge of the exact CPU and without runtime profile data. Hot methods get **re-JIT-compiled at tier 1** with Dynamic PGO. Startup is therefore fast **and** steady-state throughput stays JIT-quality, which is the main advantage over AOT for long-running servers ([12-Runtime/02-JIT.md](../12-Runtime/02-JIT.md)). In .NET 11 R2R code targets the **x86-64-v3** instruction set on Windows/Linux x64 by default, while the JIT baseline is x86-64-v2 ([11-ModernFeatures/10-DotNet11.md](../11-ModernFeatures/10-DotNet11.md)).

## Measuring the win

Compare cold-start time with and without R2R on the target hardware, in Release, from process start to the first request served. Typical gains are tens of percent of startup time for medium apps. Also check **JITStats** in PerfView or `dotnet-counters` (`methods-jitted-count`) to see how many methods are still JIT-compiled at startup ([32-Performance](../32-Performance/README.md)).

---

## Common bugs
### Expecting AOT-level startup/size

R2R speeds startup but isn't as fast as AOT (the JIT still runs for non-precompiled/hot methods), and the artifact is **larger** (IL + native), not smaller. For the absolute smallest/fastest, AOT — if you can meet its constraints.

### Forgetting the RID

R2R produces platform-specific native code, so it needs a **RID** (`-r linux-x64`). Build per target platform.

### Thinking R2R removes the JIT

The JIT is still present and **re-optimizes hot paths** at runtime (tiered compilation) and compiles anything not precompiled. R2R reduces startup JIT, it doesn't eliminate JIT.

### Using R2R when AOT would be better (or vice versa)

If your app meets AOT's constraints and wants the smallest/fastest result, AOT is better. If it needs reflection/dynamic/UI or broad library compatibility, R2R is the right choice. Pick per app.

### Ignoring the size increase

R2R artifacts are larger. In size-sensitive scenarios (tiny containers), weigh the startup gain against the size; AOT or plain IL may suit better.

---

## Performance notes

Expect assemblies roughly 2–3× larger, and slightly lower code quality until tier-1 re-JIT, which is negligible for long-running apps. R2R and trimming combine well. R2R and Native AOT are mutually exclusive choices for the same app.

---

## Summary

- **ReadyToRun (R2R)** precompiles IL to native code **at publish time, shipped alongside the IL** — so startup does **less JIT work** (faster boot) while the runtime **keeps full JIT/reflection/dynamic** capability and can **re-optimize hot methods** at runtime.
- It's the **middle ground** between IL-only (small, slow startup) and **Native AOT** (fastest/smallest, but restricted) — its defining advantage is **no compatibility cost**: works with reflection-heavy apps, UI frameworks, and any libraries, with **no code changes**.
- Use R2R when you want **faster startup but can't/won't go AOT** (MVC/reflection-heavy services, WPF/WinUI, large legacy apps, cold-start-sensitive containers); the trade-off is a **larger artifact** and a required **RID**.
- It **doesn't remove the JIT** (still re-optimizes hot paths) and isn't as fast/small as AOT — choose AOT when its constraints are acceptable, R2R otherwise.

→ Next: [07-CICD.md](07-CICD.md)
