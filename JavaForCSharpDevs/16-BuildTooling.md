# 16 — Build & Tooling

> Maps to C# [15-BuildTooling](../30-BuildTooling/README.md). `.csproj`/MSBuild becomes **Maven (`pom.xml`)** or **Gradle**, and NuGet becomes **Maven Central**.

---

## ⚡ TL;DR

1. **Two build tools, not one:** **Maven** (XML, convention-driven, ubiquitous in enterprise) and **Gradle** (Kotlin/Groovy DSL, faster, flexible). You must read both. There's no single `dotnet` CLI equivalent.
2. **`pom.xml` ≈ `.csproj`** but more verbose and with a fixed **build lifecycle** (`validate → compile → test → package → verify → install → deploy`).
3. **NuGet → Maven Central.** Coordinates are `groupId:artifactId:version` (e.g. `org.springframework.boot:spring-boot-starter-web:3.5.0`).
4. **Convention over configuration:** Maven expects `src/main/java`, `src/test/java`, `src/main/resources`. Deviating fights the tool.
5. **Output is a JAR** (or a Spring Boot "fat JAR" containing all deps), not a DLL+runtime folder. (See [Spring/07-Config-Deployment](Spring/07-Config-Deployment.md).)

---

## C# → Java mapping

| C# / .NET | Maven | Gradle |
|---|---|---|
| `.csproj` | `pom.xml` | `build.gradle(.kts)` |
| `.sln` | parent/aggregator POM | `settings.gradle` (multi-project) |
| `<PackageReference>` | `<dependency>` | `implementation "g:a:v"` |
| NuGet | Maven Central / artifact repos | same |
| `dotnet restore` | `mvn dependency:resolve` (implicit) | `gradle dependencies` |
| `dotnet build` | `mvn compile` / `mvn package` | `gradle build` |
| `dotnet test` | `mvn test` | `gradle test` |
| `dotnet run` | `mvn exec:java` / `spring-boot:run` | `gradle bootRun` |
| `dotnet publish` | `mvn package` (Spring Boot fat JAR) | `gradle bootJar` |
| `dotnet pack` | `mvn install`/`deploy` | `gradle publish` |
| `dotnet tool` | plugins / `mvnw` wrapper | `gradlew` wrapper |
| `Directory.Build.props` | parent POM `<dependencyManagement>` | convention plugins / BOM |
| MSBuild targets | lifecycle phases + plugin goals | tasks (DAG) |
| `global.json` (SDK pin) | toolchains / wrapper | toolchains / wrapper |

---

## ✅ Same as C#

- Declarative dependency management with transitive resolution.
- Central package repositories + private feeds (Artifactory/Nexus ≈ Azure Artifacts).
- Multi-module/multi-project builds, build profiles/configurations.
- Plugin ecosystems extend the build (codegen, packaging, analysis).
- A version-pinning wrapper (`mvnw`/`gradlew` ≈ committing the SDK version) for reproducible builds.

---

## 🔀 Key differences

### 1. A minimal Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>          <!-- like an assembly/namespace root -->
    <artifactId>my-app</artifactId>          <!-- the project/output name -->
    <version>1.0.0-SNAPSHOT</version>        <!-- -SNAPSHOT = mutable dev version -->
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>25</maven.compiler.release>   <!-- target JDK -->
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
            <version>3.5.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>                   <!-- test-only, like a test PackageReference -->
        </dependency>
    </dependencies>
</project>
```

Compared to a `.csproj`, it's much more verbose, but the structure maps cleanly:
`groupId:artifactId:version` is the coordinate, `<scope>` controls when a dep is on the
classpath (`compile`/`runtime`/`test`/`provided`).

### 2. The Maven lifecycle (vs MSBuild targets)

Maven runs a fixed ordered sequence of **phases**; running a phase runs all earlier ones:

```bash
mvn validate      # check the project is correct
mvn compile       # compile src/main/java
mvn test          # run unit tests (compiles test sources first)
mvn package       # build the JAR/WAR
mvn verify        # run integration tests / checks
mvn install       # copy artifact to local ~/.m2 repo (for other local builds)
mvn deploy        # push to a remote repo
```

So `mvn package` implicitly compiles and tests first. Plugins bind **goals** to phases (e.g.
the Surefire plugin's `test` goal binds to the `test` phase). This is more rigid than
MSBuild's free-form targets but predictable.

### 3. Gradle — the flexible alternative

```kotlin
// build.gradle.kts (Kotlin DSL)
plugins {
    java
    id("org.springframework.boot") version "3.5.0"
}

java {
    toolchain { languageVersion = JavaLanguageVersion.of(25) }
}

repositories { mavenCentral() }

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test { useJUnitPlatform() }
```

Gradle builds a task DAG (like MSBuild's dependency graph), supports incremental builds and
a build cache/daemon (noticeably faster on big projects), and uses a real programming DSL
instead of XML. Dependency configurations (`implementation`, `api`, `testImplementation`,
`runtimeOnly`) control visibility and the compile/runtime classpath.

### 4. Dependency coordinates & BOMs

```
org.springframework.boot : spring-boot-starter-web : 3.5.0
       groupId           :        artifactId        : version
```

A **BOM** (Bill of Materials) centralizes versions so you don't pin each dependency — Spring
Boot's parent POM / `spring-boot-dependencies` BOM is the canonical example (like
`Directory.Packages.props` central package management):

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>      <!-- now you omit versions on managed deps -->
</parent>
```

### 5. The wrapper — reproducible builds

Commit the **Maven Wrapper** (`mvnw`, `mvnw.cmd`) or **Gradle Wrapper** (`gradlew`) so every
developer/CI uses the exact build-tool version without installing it globally:

```bash
./mvnw clean package      # downloads the pinned Maven, then builds
./gradlew build
```

This is the rough equivalent of pinning the SDK with `global.json` — always use the wrapper.

### 6. Output: JARs, not DLLs

`mvn package` produces a `.jar` in `target/`. A plain JAR holds only your classes; a Spring
Boot **fat/uber JAR** (`spring-boot-maven-plugin`) bundles all dependencies and an embedded
server so `java -jar app.jar` just runs — the analog of `dotnet publish` self-contained.
(See [Spring/07-Config-Deployment](Spring/07-Config-Deployment.md).)

---

## 🪤 Traps for C# developers

- **Two tools to learn** — you can't assume Maven; many projects use Gradle (and Android is Gradle-only).
- **Respect the conventional layout** (`src/main/java`, `src/test/java`, `src/main/resources`) — fighting it means extra config.
- **`-SNAPSHOT` versions are mutable** — they re-download; release versions are immutable. Don't depend on someone's SNAPSHOT in production.
- **Transitive version conflicts ("dependency hell")** — Maven uses "nearest wins," which can silently pick the wrong version; use `mvn dependency:tree` to debug.
- **`mvn package` runs tests** — a failing test fails the build (use `-DskipTests` to skip compiling+running, `-Dmaven.test.skip=true` to skip compiling too; prefer not to).
- **Local `~/.m2/repository` cache** can go stale/corrupt — `-U` forces updates; deleting the offending folder is the usual fix.
- **No single CLI** — there's no `dotnet` that does new/build/test/run/pack uniformly; commands differ per tool.
- **JDK version mismatch** — building with a newer JDK than `release` target, or running a JAR on an older JRE, throws `UnsupportedClassVersionError`.

---

## 🎯 Idiom shift

- Expect **Maven `pom.xml`** in enterprise code and **Gradle** in newer/Android/perf-sensitive projects — be comfortable reading both.
- Let **Spring Boot's parent POM / BOM** manage versions instead of pinning everything.
- Always build via the **wrapper** (`./mvnw`, `./gradlew`).
- Think in **lifecycle phases** (Maven) or **tasks** (Gradle), and remember `package` runs tests.
- Ship a **Spring Boot fat JAR** rather than hunting for a `publish` folder.

→ Next: [17-Testing.md](17-Testing.md)
