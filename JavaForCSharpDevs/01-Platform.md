# 01 — Platform & Tooling

> Maps to C# [00-Introduction](../00-Introduction/README.md). The runtime, the compiler, project layout, and "hello world".

---

## ⚡ TL;DR

1. **JVM ≈ CLR, bytecode ≈ IL, JDK ≈ .NET SDK.** Same managed-runtime story: GC, JIT, sandboxed VM.
2. **There is no single "`dotnet` CLI".** You compile with `javac`, run with `java`, and orchestrate everything with **Maven** or **Gradle**.
3. **The folder structure must match the package name.** `package com.acme.app;` → file lives in `com/acme/app/`. This is enforced, unlike C# namespaces.
4. **One public class per file**, and the file name must match the public class name.
5. **`java` can run a single source file directly** (`java Hello.java`, JDK 11+), and Java 25 adds **compact source files** with an instance `main` — the closest thing to C#'s top-level statements.

---

## C# → Java mapping

| Concept | C# / .NET | Java |
|---|---|---|
| Runtime VM | CLR | JVM (HotSpot is the reference impl) |
| Compiler output | IL in a `.dll`/`.exe` | bytecode in `.class` files (often zipped into a `.jar`) |
| Standard library | BCL | JDK class library |
| Toolchain | .NET SDK | JDK |
| Compile | `dotnet build` (Roslyn) | `javac` |
| Run | `dotnet run` | `java` |
| JIT | RyuJIT + tiered compilation | HotSpot C1/C2 + tiered compilation |
| AOT | Native AOT | GraalVM Native Image |
| Package unit | assembly (`.dll`) | JAR (`.jar`) / module |
| Versioning | .NET 6/7/8/9/10 | Java 8/11/17/21/**25** (LTS every 2 years) |

---

## ✅ Same as C#

- Managed memory with a tracing garbage collector. No manual `free`.
- JIT compilation with tiered warm-up; long-running processes get hot-path optimization.
- A huge standard library; rich reflection; exceptions; threads.
- Cross-platform (Windows/Linux/macOS).
- "Write once, the VM abstracts the OS" — same value proposition as .NET Core.

---

## 🔀 Key differences

### 1. The JDK, JRE, and versions

- **JDK** = compiler (`javac`) + tools + the runtime. This is what you install to develop. Like the .NET SDK.
- **JRE** = just the runtime (historically shipped separately; now usually you just ship a trimmed JDK or a `jlink` image). You rarely install a standalone JRE anymore.
- **LTS releases** matter: Java **8, 11, 17, 21, 25** are LTS. Non-LTS releases (e.g. 22, 23, 24) ship every 6 months but most shops run LTS. Java 25 is the current LTS (Sept 2025).
- Popular distributions: **Eclipse Temurin (Adoptium)**, Amazon Corretto, Azul Zulu, Oracle JDK, GraalVM. They're all the same OpenJDK with different support/branding — pick Temurin if unsure.

### 2. Compile and run — there is no `dotnet`

```bash
# C#
dotnet new console -o App
dotnet run

# Java — the raw tools
javac Hello.java        # produces Hello.class
java Hello              # runs the Hello class's main()

# Java — single-file mode (JDK 11+), no explicit compile step
java Hello.java
```

In practice you never call `javac` by hand on a real project — **Maven or Gradle** drives compilation, dependencies, and packaging. See [16-BuildTooling](16-BuildTooling.md).

### 3. Packages are folders (enforced)

C# namespaces are decoupled from the file system. Java packages are not:

```java
// File MUST be at:  src/main/java/com/acme/app/Greeter.java
package com.acme.app;

public class Greeter {           // public class name == file name
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

- Package names are **lowercase, reverse-DNS** (`com.acme.app`).
- `import com.acme.app.Greeter;` instead of `using`.
- `import static java.lang.Math.max;` ≈ `using static`.
- There is no `global using`; every file imports what it needs (the IDE manages this).

### 4. Hello world — three eras

```java
// Classic (any Java version): an explicit class with a static main(String[])
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, world");
    }
}
```

```java
// Java 25 — compact source file + instance main (JEP 512).
// No class declaration, no static, no String[] needed. The closest to C# top-level statements.
void main() {
    System.out.println("Hello, world");
    IO.println("Hello again");   // java.lang.IO convenience, auto-imported
}
```

C#'s top-level statements have existed since C# 9; Java only reached the equivalent in 25. Most existing code you'll read uses the classic `public static void main(String[] args)` form — memorize it.

### 5. The module system (JPMS) — optional, often ignored

Java 9 introduced **modules** (`module-info.java`) — a stronger encapsulation boundary than the classpath. It's analogous to assemblies + `InternalsVisibleTo`, but stricter.

```java
// module-info.java
module com.acme.app {
    requires java.net.http;
    exports com.acme.app.api;
}
```

Reality check: **most application code (including most Spring Boot apps) does not use JPMS** and runs on the classic *classpath*. You'll mainly encounter modules inside the JDK itself. Don't sink time here early.

### 6. Classpath vs module-path

- **Classpath**: the list of JARs/folders the JVM searches for classes (the `-cp` flag). The everyday model.
- **Module-path**: used when you opt into JPMS.

There's no exact .NET analogue to "classpath hell"; .NET resolves assemblies more automatically. With Java, the build tool assembles the classpath for you.

---

## 🪤 Traps for C# developers

- **`java Hello` not `java Hello.class`** — you pass the *class name*, not the file.
- **Forgetting the folder = package rule** → `javac` error or `NoClassDefFoundError` at runtime.
- **`public static void main(String[] args)` is the magic signature.** Misspell it (e.g. lowercase `string`, wrong array) and the JVM won't find an entry point. There's no `Program.cs` convention.
- **No `decimal`, no top-level `Main` partial-class generation** — Java's entry point is plain and explicit (pre-25).
- **Checked exceptions exist** (see [02-Fundamentals](02-Fundamentals.md)) — `main` can `throws Exception`, which you'll see a lot in samples.

---

## 🎯 Idiom shift

- Set up your IDE first: **IntelliJ IDEA** is the de-facto standard (think Rider, by the same company JetBrains). VS Code + the Java extension pack also works; Eclipse is still around.
- Let Maven/Gradle drive everything; treat `javac`/`java` as implementation detail.
- Default to the latest LTS (Java 25) for new projects; expect to *encounter* 17 and 21 in existing codebases.

→ Next: [02-Fundamentals.md](02-Fundamentals.md)
