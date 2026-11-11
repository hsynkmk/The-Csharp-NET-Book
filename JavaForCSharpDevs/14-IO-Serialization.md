# 14 — I/O & Serialization

> Maps to C# [13-IO](../15-IO/README.md). `System.IO` becomes `java.io`/`java.nio`, and there's **no built-in JSON** — everyone uses **Jackson**.

---

## ⚡ TL;DR

1. **Two I/O worlds:** legacy `java.io` (streams/readers) and modern **`java.nio.file`** (`Path`, `Files`) — use NIO for files. `File`/`Path` ≈ `FileInfo`/`Path`.
2. **No built-in JSON serializer** like `System.Text.Json`. The de-facto standard is **Jackson** (`ObjectMapper`); Gson is the lighter alternative. Spring Boot bundles Jackson.
3. **`Files` is your one-stop helper:** `Files.readString`, `Files.writeString`, `Files.lines`, `Files.copy` — much like `File.ReadAllText` etc.
4. **Always use try-with-resources** for streams/readers (they're `AutoCloseable`) — see [10-MemoryPerformance](10-MemoryPerformance.md).
5. **Avoid Java's built-in `Serializable`** (binary, insecure, brittle). It's not the equivalent of JSON serialization — it's closer to `BinaryFormatter`, which is also discouraged in .NET.

---

## C# → Java mapping

| C# | Java |
|---|---|
| `File.ReadAllText(p)` | `Files.readString(Path.of(p))` |
| `File.WriteAllText(p, s)` | `Files.writeString(path, s)` |
| `File.ReadAllLines` | `Files.readAllLines` / `Files.lines` (stream) |
| `File.Exists` | `Files.exists(path)` |
| `Path.Combine(a, b)` | `Path.of(a, b)` / `dir.resolve(b)` |
| `Directory.CreateDirectory` | `Files.createDirectories(path)` |
| `FileStream` | `Files.newInputStream` / `FileInputStream` |
| `StreamReader` / `StreamWriter` | `BufferedReader` / `BufferedWriter` |
| `MemoryStream` | `ByteArrayInputStream` / `ByteArrayOutputStream` |
| `using (var s = ...)` | `try (var s = ...) { }` |
| `System.Text.Json` (`JsonSerializer`) | **Jackson** `ObjectMapper` (external) |
| `[JsonPropertyName("x")]` | `@JsonProperty("x")` (Jackson) |
| `[JsonIgnore]` | `@JsonIgnore` |
| `JsonSerializerOptions` | `ObjectMapper` config / `@JsonInclude` |
| `XmlSerializer` | JAXB (`jakarta.xml.bind`) |
| `[Serializable]` / `BinaryFormatter` | `implements Serializable` (discouraged) |
| `HttpClient` | `java.net.http.HttpClient` |

---

## ✅ Same as C#

- Stream abstractions layered for buffering/encoding (byte streams vs char readers).
- Synchronous and async file APIs both exist (`Files.*` blocking; `AsynchronousFileChannel` for async — though virtual threads make blocking fine, see [09-Concurrency](09-Concurrency.md)).
- Path manipulation, directory walking, temp files, file watching all have direct analogs.
- JSON attribute-driven (annotation-driven) shaping of output is conceptually identical.

---

## 🔀 Key differences

### 1. File reading/writing — prefer `java.nio.file`

```csharp
// C#
string text = File.ReadAllText("data.txt");
File.WriteAllText("out.txt", text);
foreach (var line in File.ReadLines("big.txt")) Process(line);
```

```java
// Java
Path path = Path.of("data.txt");
String text = Files.readString(path);                  // UTF-8 by default (Java 18+)
Files.writeString(Path.of("out.txt"), text);

try (Stream<String> lines = Files.lines(Path.of("big.txt"))) {   // lazy, must close
    lines.forEach(this::process);
}
```

`Path` is immutable; build paths with `Path.of(...)` or `dir.resolve("child")`. `Files`
holds the static helpers (read/write/copy/move/delete/exists/createDirectories/walk).

### 2. Streams & readers with try-with-resources

```java
// byte stream + char reader, buffered, auto-closed
try (var in = Files.newBufferedReader(Path.of("data.txt"))) {
    String line;
    while ((line = in.readLine()) != null) { /* ... */ }
}

// binary
try (var out = new BufferedOutputStream(Files.newOutputStream(path))) {
    out.write(bytes);
}
```

Encoding: modern `Files`/`String` default to **UTF-8** (Java 18+ made UTF-8 the default
charset platform-wide — previously it was platform-dependent, a notorious bug source).

### 3. JSON: Jackson is the standard (not in the JDK)

```java
// Add com.fasterxml.jackson.core:jackson-databind (Spring Boot includes it)
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());   // for java.time types
mapper.findAndRegisterModules();

// serialize
String json = mapper.writeValueAsString(user);

// deserialize
User u = mapper.readValue(json, User.class);

// generics need TypeReference (erasure — see 05-Generics / 13-Reflection)
List<User> users = mapper.readValue(json, new TypeReference<List<User>>() {});
```

Shaping with annotations:

```java
public record User(
    @JsonProperty("user_name") String name,
    @JsonIgnore String password,
    @JsonInclude(JsonInclude.Include.NON_NULL) String nickname
) {}
```

```csharp
// C# equivalent
public record User(
    [property: JsonPropertyName("user_name")] string Name,
    [property: JsonIgnore] string Password,
    string? Nickname);
```

Records work great as DTOs with Jackson (Jackson 2.12+ supports them natively). In Spring
Boot, `@RestController` methods serialize/deserialize via Jackson automatically — you rarely
touch `ObjectMapper` directly. (See [Spring/02-SpringBoot-Web](Spring/02-SpringBoot-Web.md).)

### 4. `Serializable` is *not* JSON — and you should avoid it

Java's `java.io.Serializable` is a built-in **binary** object-graph format:

```java
class Session implements Serializable {
    private static final long serialVersionUID = 1L;   // version stamp; mismatches break loads
    private transient String secret;                    // 'transient' = don't serialize (≈ [JsonIgnore])
}
```

It's brittle (version skew), security-sensitive (deserialization gadget attacks), and not
human-readable — much like .NET's deprecated `BinaryFormatter`. Use JSON (Jackson) for
data interchange and persistence; reserve `Serializable` for the rare framework that demands
it (some caches, RMI, old session stores).

### 5. XML and other formats

- **XML:** JAXB (`jakarta.xml.bind`, annotations like `@XmlRootElement`) ≈ `XmlSerializer`; or Jackson's XML module.
- **CSV/YAML/etc.:** Jackson has modules (`jackson-dataformat-yaml`, `-csv`); Spring Boot uses SnakeYAML for `application.yml`.

### 6. HTTP client (JDK built-in)

```java
HttpClient client = HttpClient.newHttpClient();
HttpRequest req = HttpRequest.newBuilder(URI.create("https://api.example.com/users"))
        .header("Accept", "application/json")
        .GET().build();
HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
String body = resp.body();
```

`java.net.http.HttpClient` (JDK 11+) ≈ `HttpClient`. In Spring you'll usually use
`RestClient`/`WebClient` instead (see [Spring/05-Caching-Resilience-Http](Spring/05-Caching-Resilience-Http.md)).

---

## 🪤 Traps for C# developers

- **There's no built-in JSON** — don't look for `System.Text.Json`; add Jackson (or use Spring Boot's bundled copy).
- **Generic deserialization needs `TypeReference`** — `readValue(json, List.class)` loses the element type (erasure).
- **`Files.lines`/`Files.walk` return streams you must close** — wrap in try-with-resources or you leak file handles.
- **Pre-Java-18 default charset was platform-dependent** — old code reading without an explicit charset breaks across OSes; always specify UTF-8 on older runtimes.
- **`Serializable` ≠ serialization-for-APIs** — it's binary, insecure, and versioning-fragile; don't reach for it as your JSON replacement.
- **`transient` vs `@JsonIgnore`** — `transient` only affects Java serialization, not Jackson; use `@JsonIgnore` for JSON.
- **`Path` is immutable** — `resolve`/`getParent` return new paths; there's no in-place mutation.
- **Jackson needs a no-arg constructor or annotated constructor** for non-records — a class with only an all-args constructor may fail to deserialize without `@JsonCreator`.

---

## 🎯 Idiom shift

- Use **`java.nio.file` (`Path`/`Files`)** for filesystem work; treat `java.io` streams as the lower layer.
- Wrap every stream/reader in **try-with-resources**.
- Make **Jackson `ObjectMapper`** (or Spring's auto-configured one) your JSON tool; annotate DTOs with `@JsonProperty`/`@JsonIgnore`.
- Use **records as DTOs** and `TypeReference` for generic payloads.
- Avoid `Serializable`; prefer JSON for persistence and interchange.

→ Next: [15-InteropNative.md](15-InteropNative.md)
