# 12 — Modern Java (version history 8 → 25)

> Maps to C# [11-ModernFeatures](../11-ModernFeatures/README.md). The "what changed in which version" reference, plus how Java's release/preview model differs from C#'s.

---

## ⚡ TL;DR

1. **Six-month release cadence** (since Java 9), with an **LTS every 2 years**: 8, 11, 17, 21, **25**. Most shops run an LTS; this guide targets **Java 25 (Sept 2025)**.
2. **JEPs, not "C# version features."** Each change is a JDK Enhancement Proposal; big ones land as **preview** features first (opt-in with `--enable-preview`) before becoming permanent.
3. **The modern leap is Java 8 → 21+:** lambdas/streams (8), modules (9), `var` (10), records/sealed/switch patterns (16/17/21), **virtual threads (21)**, structured concurrency & scoped values (25).
4. **No `LangVersion` knob.** You target a JDK release with `--release N` (or Maven/Gradle config); the bytecode version is tied to the JDK, not a per-feature flag.

---

## C# → Java release-model mapping

| C# concept | Java equivalent |
|---|---|
| C# language version (`<LangVersion>`) | JDK release target (`--release 25`) |
| `net8.0` TFM | `--release` / bytecode major version (e.g. class file 69 = Java 25) |
| Preview features (`<EnablePreview>`) | preview JEPs (`--enable-preview`, single release only) |
| Roslyn | `javac` |
| "C# 12 added X" | "JEP NNN delivered X in Java N" |
| Out-of-band via NuGet | mostly in the JDK; some via libraries |

---

## ✅ Same as C#

- Both evolve fast with regular releases and a preview channel for risky features.
- Pattern matching, records, and concise data types arrived in both, converging on similar ergonomics.
- Both keep strong backward compatibility — old bytecode/IL keeps running.

---

## 🔀 Key differences

### 1. The cadence and LTS model

- **Feature releases** ship every March and September (Java 9 onward). Non-LTS releases get
  ~6 months of updates — fine for hobby use, not for production longevity.
- **LTS releases** (8, 11, 17, 21, 25) get years of vendor support. Pick an LTS for real work.
- Multiple vendors ship the JDK from the same OpenJDK source: **Eclipse Temurin (Adoptium)**,
  Amazon Corretto, Azul Zulu, Microsoft Build of OpenJDK, Oracle JDK, etc. (See [01-Platform](01-Platform.md).)

### 2. Preview & incubator features

A feature can ship as **preview** (language/VM, e.g. virtual threads were preview in 19–20)
or **incubator** (APIs, e.g. the FFM API). You must opt in:

```bash
javac --release 25 --enable-preview Main.java
java  --enable-preview Main
```

Preview features can change between releases and are enabled per-release only — unlike C#
preview features, which are gated by `<LangVersion>preview</LangVersion>` in the project.

### 3. The feature timeline (what landed when)

| Version (year) | LTS | Headline features |
|---|---|---|
| **8** (2014) | ✅ | Lambdas, **Streams**, functional interfaces, `java.time`, `Optional`, default methods |
| 9 (2017) | | **Modules (JPMS)**, JShell (REPL), collection factories `List.of` |
| 10 (2018) | | `var` (local type inference) |
| **11** (2018) | ✅ | `java.net.http.HttpClient`, `String` methods, run `.java` directly |
| 14 (2020) | | `switch` **expressions**, helpful NPE messages |
| 15 (2020) | | **Text blocks** |
| 16 (2021) | | **Records**, **pattern `instanceof`** |
| **17** (2021) | ✅ | **Sealed classes**, finalized records/patterns |
| 19–20 (2022–23) | | Virtual threads (preview), structured concurrency (incubator), FFM (preview) |
| **21** (2023) | ✅ | **Virtual threads**, **pattern matching for `switch`**, **record patterns**, sequenced collections |
| 22 (2024) | | **FFM API** finalized, unnamed variables `_`, statements before `super()` |
| 23–24 (2024–25) | | Stream gatherers, more pattern/primitive-pattern previews, ZGC generational default |
| **25** (2025) | ✅ | **Structured concurrency** & **scoped values** finalized, **compact source files & instance `main`** (JEP 512), module import declarations, flexible constructor bodies |

### 4. Java 25 quality-of-life: simpler entry points

Java 25 finalized "compact source files" — you can write a runnable program without the
ceremony, closing the gap with C# top-level statements:

```java
// Java 25 (JEP 512) — no class, no String[] args, no System.out import needed
void main() {
    IO.println("Hello, world!");
}
```

```csharp
// C# top-level statements
Console.WriteLine("Hello, world!");
```

Run it directly: `java Hello.java`. This is aimed at beginners/scripts; production code still
uses full classes.

### 5. Scoped values (Java 25) ≈ a better `AsyncLocal`

```java
// Immutable, inheritable-by-structured-tasks context value — replaces misuse of ThreadLocal
private static final ScopedValue<User> CURRENT_USER = ScopedValue.newInstance();

ScopedValue.where(CURRENT_USER, user).run(() -> {
    handleRequest();           // CURRENT_USER.get() available throughout, immutable
});
```

This pairs with virtual threads + structured concurrency (see [09-Concurrency](09-Concurrency.md))
and is the idiomatic replacement for `ThreadLocal` in request-scoped code — closest to C#'s
`AsyncLocal<T>` but immutable and bounded to a dynamic scope.

---

## 🪤 Traps for C# developers

- **Don't run a non-LTS in production** — support windows are short. Default to 17/21/25.
- **Preview features need `--enable-preview` at *both* compile and run time,** and are tied to the exact release — code may not recompile on the next JDK without changes.
- **There's no per-feature language version** — you target a JDK release; you can't mix "Java 17 language with Java 21 features."
- **"Java 8 style" is everywhere** — lots of real code predates records/var/streams idioms; you'll read pre-8 patterns (anonymous classes, raw loops) constantly.
- **Module system (JPMS) is optional and often skipped** — many apps still use the classpath, not modules; don't assume `module-info.java` exists.
- **`var` (Java 10) ≠ `dynamic`** — it's static inference, locals only.

---

## 🎯 Idiom shift

- Target an **LTS (21 or 25)**; reach for virtual threads, records, sealed types, and pattern switches as the default modern style.
- Treat **preview features as experiments** — don't ship them unless you accept the churn.
- When reading old code, mentally map pre-8 patterns (anonymous inner classes, manual loops) to their modern stream/lambda/record equivalents.
- Use **scoped values** (not `ThreadLocal`) for request context in new code.

→ Next: [13-Reflection-Annotations.md](13-Reflection-Annotations.md)
