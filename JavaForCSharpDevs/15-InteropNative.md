# 15 — Interop & Native

> Maps to C# [14-InteropAOT](../16-InteropAOT/README.md). P/Invoke becomes **JNI + the Foreign Function & Memory (FFM) API**, and Native AOT becomes **GraalVM Native Image**.

---

## ⚡ TL;DR

1. **Two native-calling stories:** legacy **JNI** (verbose, C glue code) and the modern **FFM API** (`java.lang.foreign`, finalized Java 22) — FFM is the real P/Invoke analog.
2. **No `[DllImport]`/`extern`.** With FFM you look up a symbol from a loaded library and build a `MethodHandle` for it at runtime (or generate bindings with **jextract**).
3. **No `Marshal`/`Span`.** Native memory is `MemorySegment` allocated from an `Arena` (deterministic free) — see [10-MemoryPerformance](10-MemoryPerformance.md).
4. **AOT:** Java's answer to Native AOT is **GraalVM Native Image** — ahead-of-time compile to a standalone native executable with fast startup and low memory, at the cost of a closed-world assumption (reflection/proxies need configuration).
5. **The JVM is the "interop layer" for languages** — Kotlin, Scala, Groovy, Clojure all run on it and call Java directly (no equivalent of C#'s single-CLR-multi-language story, but the same idea).

---

## C# → Java mapping

| C# | Java |
|---|---|
| `[DllImport("lib")] extern` | FFM `Linker.downcallHandle(...)` / jextract bindings |
| P/Invoke marshalling | FFM `MemorySegment` + `ValueLayout`, manual layout |
| `Marshal.AllocHGlobal` / `free` | `Arena.allocate(...)` (auto-freed on arena close) |
| `unsafe` / pointers / `fixed` | `MemorySegment` (bounds-checked) |
| `Span<T>`/`Memory<T>` | `MemorySegment` slices |
| `GCHandle` (pin) | not needed (FFM copies/uses off-heap segments) |
| callbacks to native (`delegate`) | FFM **upcall** stubs (`Linker.upcallStub`) |
| C++/CLI | *(none)* — use JNI or FFM |
| COM interop | *(none)* |
| **Native AOT** (`PublishAot`) | **GraalVM Native Image** (`native-image`) |
| `[UnmanagedCallersOnly]` | FFM upcall stub |
| ReadyToRun / crossgen | GraalVM / Leyden (emerging) |

---

## ✅ Same as C#

- You can call into C libraries, pass structs/pointers, and receive callbacks.
- Native memory is off-heap and must be managed (the GC doesn't track it).
- AOT compilation trades runtime flexibility (reflection) for startup speed and small footprint — same tradeoff as Native AOT.
- Interop is the "escape hatch" — most apps never need it.

---

## 🔀 Key differences

### 1. The FFM API replaces P/Invoke (Java 22+)

```csharp
// C# — declarative
[DllImport("c")] static extern long strlen(string s);
long n = strlen("hello");
```

```java
// Java FFM — look up the symbol, describe the signature, build a handle
Linker linker = Linker.nativeLinker();
SymbolLookup stdlib = linker.defaultLookup();
MethodHandle strlen = linker.downcallHandle(
        stdlib.find("strlen").orElseThrow(),
        FunctionDescriptor.of(ValueLayout.JAVA_LONG, ValueLayout.ADDRESS));

try (Arena arena = Arena.ofConfined()) {
    MemorySegment cString = arena.allocateUtf8String("hello");   // off-heap, freed on close
    long n = (long) strlen.invoke(cString);                      // 5
}
```

It's more verbose than `[DllImport]` because it's explicit and type-safe (no hidden
marshalling). For real libraries you generate bindings with **jextract**, which reads C
headers and emits the `MethodHandle`/layout boilerplate (conceptually like a P/Invoke
generator).

### 2. JNI — the legacy path

Before FFM, native interop meant **JNI**: declare `native` methods in Java, generate C
headers, write C glue using the `JNIEnv*` API, compile to a `.so`/`.dll`, and `System.loadLibrary`.

```java
class Native {
    static { System.loadLibrary("mylib"); }
    native int compute(int x);     // implemented in C via JNI
}
```

JNI is painful (manual reference management, error-prone), which is exactly why FFM exists.
Prefer FFM for new code; you'll still meet JNI in existing native integrations.

### 3. Native memory with `Arena` (no `Marshal`, no `unsafe`)

```java
try (Arena arena = Arena.ofConfined()) {            // confined to this thread, freed on close
    MemorySegment buf = arena.allocate(ValueLayout.JAVA_INT, 4);   // 4 ints
    buf.setAtIndex(ValueLayout.JAVA_INT, 0, 42);
    int v = buf.getAtIndex(ValueLayout.JAVA_INT, 0);
}   // memory deterministically freed here
```

`Arena.ofShared()` for cross-thread, `Arena.global()` for never-freed. Access is
bounds-checked, so it's far safer than `unsafe`/pointers.

### 4. GraalVM Native Image ≈ Native AOT

```bash
# build a standalone native executable (no JVM needed at runtime)
native-image -jar app.jar
./app      # millisecond startup, low memory — great for CLIs, serverless, containers
```

Spring Boot has first-class support (`mvn -Pnative native:compile` / the AOT engine generates
the needed hints). Like Native AOT:

- **Pros:** instant startup, low memory, single binary — ideal for serverless/Kubernetes scale-to-zero.
- **Cons / closed-world assumption:** reflection, dynamic proxies, resources, and JNI must be
  **declared** (via `reachability-metadata.json` or framework hints). Code that reflects
  freely at runtime may break unless configured — same class of problem as Native AOT
  trimming. This is why annotation-processor/compile-time codegen (Lombok, MapStruct,
  Spring AOT) is preferred over runtime reflection (see [13-Reflection-Annotations](13-Reflection-Annotations.md)).

### 5. The JVM as a multi-language platform

The CLR runs many languages; so does the JVM — but the JVM's polyglot story is even broader
in practice: **Kotlin** (Android's default, great Java interop), **Scala**, **Groovy**,
**Clojure**, and (via GraalVM's Truffle) even JavaScript/Python/Ruby. They all compile to
bytecode and call Java libraries directly. For a C# dev, Kotlin is the closest "nicer C#-like"
experience on the JVM.

---

## 🪤 Traps for C# developers

- **No `[DllImport]`** — FFM is imperative setup, not a declarative attribute; budget more boilerplate (or use jextract).
- **FFM/`MemorySegment` is preview-then-final by version** — finalized in Java 22; on older LTS (17) it's incubating and needs `--enable-preview`.
- **`Arena` scoping is the safety model** — using a segment after its arena closes throws; don't leak segments past the `try`.
- **GraalVM closed-world breaks reflection-heavy code** — you must supply reachability metadata; "works on JVM, fails as native" is the common surprise.
- **JNI manages references manually** — local/global ref leaks crash long-running processes; avoid JNI unless required.
- **No automatic struct marshalling** — you describe memory layouts (`MemoryLayout`/`ValueLayout`) by hand or via jextract.
- **Native AOT habits don't transfer 1:1** — the tooling (`native-image`), config format, and build integration are entirely different.

---

## 🎯 Idiom shift

- For new native interop, learn the **FFM API** (`Linker`, `MethodHandle`, `MemorySegment`, `Arena`) and **jextract**; treat JNI as legacy.
- Manage native memory with **`Arena`** (deterministic, bounds-checked) instead of `Marshal`/`unsafe`.
- For fast-start/low-memory deployments, target **GraalVM Native Image** and lean on **compile-time codegen** to stay AOT-friendly.
- If you want a more C#-like language on the JVM, look at **Kotlin** — it interops seamlessly with the Java you're learning.

→ Next: [16-BuildTooling.md](16-BuildTooling.md)
