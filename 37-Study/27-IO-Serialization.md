# 27 — I/O, Serialization, Encoding & Globalization

## ⚡ 30-second answer

A **`Stream`** is a one-dimensional sequence of bytes with a cursor — the same abstraction over files, network, and memory, composed with the **decorator** pattern (`GZipStream` wrapping `FileStream`). Always `await` file and network I/O and always `Dispose` (buffered data is lost if you do not flush). **`System.Text.Json`** is the built-in serializer: fast, allocation-light, UTF-8 first, **case-sensitive and stricter than Newtonsoft by default**, and it has a **source generator** for AOT and speed. The two evergreen bugs live here: **`JsonSerializerOptions` created per call** (it caches reflection metadata — recreating it destroys performance) and **culture-dependent formatting** — use `InvariantCulture` for anything persisted or transmitted, `CurrentCulture` only for text a human reads.

---

## Core mechanics

**Streams compose**:
```csharp
await using var file = new FileStream(path, FileMode.Open, FileAccess.Read,
                                      FileShare.Read, bufferSize: 4096, useAsync: true);
await using var gzip = new GZipStream(file, CompressionMode.Decompress);
using var reader = new StreamReader(gzip, Encoding.UTF8);
string line = await reader.ReadLineAsync();
```
`Stream` is bytes; `TextReader`/`TextWriter` add an **encoding** to give you characters. Disposing the outer stream disposes the chain.

**System.Text.Json**:
```csharp
// Cache this — it is thread-safe and caches per-type metadata.
static readonly JsonSerializerOptions Opts = new(JsonSerializerDefaults.Web) {
    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
    DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
};

string json = JsonSerializer.Serialize(order, Opts);
var back = JsonSerializer.Deserialize<Order>(json, Opts);
byte[] utf8 = JsonSerializer.SerializeToUtf8Bytes(order, Opts);   // skips the string
```

**Source generation** — compile-time metadata, no reflection, AOT-safe:
```csharp
[JsonSerializable(typeof(Order))]
partial class AppJsonContext : JsonSerializerContext { }

JsonSerializer.Serialize(order, AppJsonContext.Default.Order);
```

**Encoding** turns characters into bytes:
```csharp
byte[] b = Encoding.UTF8.GetBytes("héllo");   // 6 bytes for 5 chars — é is 2 bytes
```
.NET strings are **UTF-16 in memory**; UTF-8 is the wire/file default. `new UTF8Encoding(false)` writes **no BOM** — usually what you want for interop.

**Globalization — the golden rule**: **invariant for machines, current for humans.**
```csharp
d.ToString(CultureInfo.InvariantCulture);                  // persistence / APIs
double.Parse(text, CultureInfo.InvariantCulture);          // reading it back
price.ToString("C", CultureInfo.CurrentCulture);           // shown to a user
```

---

## Comparison tables

| | System.Text.Json | Newtonsoft.Json |
|---|---|---|
| Speed / allocations | faster, UTF-8 native | slower, UTF-16 |
| Default casing on read | **case-sensitive** | case-insensitive |
| Fields | properties only (opt in with `IncludeFields`) | fields + properties |
| Cycles | throws unless `ReferenceHandler` set | handled via settings |
| AOT / trimming | **source generator available** | reflection only |
| Flexibility | stricter, fewer hooks | very extensible, `dynamic` friendly |

| `StringComparison` | Use for |
|---|---|
| `Ordinal` | keys, IDs, paths, protocol tokens — fast, culture-free |
| `OrdinalIgnoreCase` | case-insensitive keys, header names |
| `CurrentCulture` | sorting/comparing text shown to users |
| `InvariantCulture` | rare — mostly legacy persistence |

| Need | Use |
|---|---|
| Whole small file | `File.ReadAllTextAsync` / `WriteAllTextAsync` |
| Large / streaming | `FileStream` + `StreamReader`, or `await foreach` over `ReadLinesAsync` |
| Read-only JSON, low alloc | `JsonDocument` / `JsonElement` |
| Mutable JSON DOM | `JsonNode` |
| Max throughput | `Utf8JsonReader` / `Utf8JsonWriter` |

---

## 🪤 Traps & gotchas

- **Creating `JsonSerializerOptions` per call** destroys performance — the instance caches per-type reflection metadata, so a fresh one re-reflects over the whole graph every time. Make it `static readonly`.
- **The culture bug**: on a German machine `1234.56.ToString()` is `"1234,56"`; parsed on a US machine that becomes **123456**. Silent data corruption. Always `InvariantCulture` for persistence.
- **STJ is case-sensitive on deserialize** by default — `{"name":...}` will not bind to `Name` unless you set `PropertyNameCaseInsensitive` or a camelCase policy. (ASP.NET Core's `Web` defaults already do.)
- **STJ ignores fields** — only public properties are serialized. Add `[JsonInclude]` or `IncludeFields = true`.
- **Private/`init` setters**: STJ needs a way in — a public setter, `[JsonInclude]`, or a `[JsonConstructor]`. Otherwise properties round-trip as `null`/default with **no error**.
- **`JsonDocument` is `IDisposable` and pools its buffers** — returning a `JsonElement` after disposing the document gives you undefined data. `Clone()` it first.
- **Forgetting to flush/dispose a writer** silently truncates the file — buffered bytes are never written.
- **`ToUpper()`/`ToLower()` are culture-sensitive**: the Turkish-I problem means `"I".ToLower()` is `"ı"` in `tr-TR`, breaking case-insensitive comparisons. Use `ToUpperInvariant`, or better, `string.Equals(a, b, StringComparison.OrdinalIgnoreCase)`.
- **Sync-over-async file I/O** (`.Result` on a stream call, or sync methods on a request path) blocks a thread-pool thread and causes starvation ([10-AsyncAwait.md](10-AsyncAwait.md)).
- **A `FileStream` is only truly async if you construct it with `useAsync: true`** (or `FileOptions.Asynchronous`) — otherwise `ReadAsync` just does blocking I/O on a pool thread.
- **BOM surprises**: writing UTF-8 with a BOM breaks many parsers and shell tools; the default `Encoding.UTF8` **emits a BOM** when used with `StreamWriter`. Use `new UTF8Encoding(false)`.
- **Circular references throw** in STJ unless you set `ReferenceHandler.IgnoreCycles` — a classic EF-entity-to-JSON failure ([17-EFCore.md](17-EFCore.md)).

---

## ❓ Likely questions

**Q: What is a `Stream` and why the decorator pattern?**
A: An abstraction over a byte sequence with a cursor, identical for files, sockets, and memory. Decorators (`GZipStream`, `CryptoStream`, `BufferedStream`) wrap another stream to add behaviour, so compression/encryption compose without every source reimplementing them.

**Q: `System.Text.Json` vs `Newtonsoft.Json`?**
A: STJ is the built-in, faster, UTF-8-native, AOT-capable option with stricter defaults (case-sensitive, properties only). Newtonsoft is more permissive and extensible — still the pragmatic choice for complex custom serialization or legacy behaviour.

**Q: How do you make JSON serialization fast?**
A: Cache `JsonSerializerOptions`; serialize to UTF-8 bytes or straight to a stream rather than to a `string`; use the **source generator** to eliminate reflection.

**Q: Why would deserialization silently produce nulls?**
A: Casing mismatch (STJ is case-sensitive), the member is a **field** not a property, or there is no accessible setter/constructor. No exception is thrown — the property is simply never set.

**Q: What is the difference between `Encoding.UTF8` and `new UTF8Encoding(false)`?**
A: The former emits a **BOM** when writing through a `StreamWriter`; the latter does not. BOMs break many downstream parsers.

**Q: When do you use `InvariantCulture`?**
A: Any machine-readable value — files, APIs, logs, database round-trips. `CurrentCulture` only for display.

**Q: How do you compare strings correctly?**
A: Pass a `StringComparison` explicitly. `Ordinal`/`OrdinalIgnoreCase` for identifiers and keys; culture-aware comparison only for user-facing sorting.

**Q: Why does `"😀".Length` return 2, and how does that interact with encoding?**
A: .NET strings are UTF-16, and that codepoint needs a surrogate pair. Encoded as UTF-8 it is 4 bytes — so character count, `Length`, and byte count are three different numbers.

**Q: How do you read a 10 GB file?**
A: Stream it — `StreamReader.ReadLineAsync` or `File.ReadLinesAsync` — never `ReadAllText`, which allocates the whole file (and lands on the Large Object Heap).

---

## 🎓 Senior Extra

- **`JsonSerializerOptions` becomes immutable after first use** — it caches a per-type metadata resolver, which is exactly why sharing one instance is fast and mutating it later throws.
- **Polymorphic serialization** now has a first-class form: `[JsonDerivedType(typeof(Dog), "dog")]` writes a type discriminator. Before this, deserializing a base-typed property silently dropped derived members — and hand-rolled type handling (like Newtonsoft's `TypeNameHandling.All`) is a well-known **remote code execution** vector, so never enable it on untrusted input.
- **`Utf8JsonReader` is a `ref struct`** over a `ReadOnlySpan<byte>` — it cannot be stored in a field, captured in a lambda, or used across an `await`. That constraint is what makes it allocation-free ([13-MemoryAndGC.md](13-MemoryAndGC.md)).
- **`System.IO.Pipelines`** solves the "parse a message split across buffer boundaries" problem that plagues raw `Stream` code — it manages pooled buffers and back-pressure, and is what Kestrel is built on.
- **`RandomAccess`** (.NET 6+) does offset-based file reads/writes without a `FileStream` cursor, so concurrent reads of one file need no locking or duplicate handles.
- **Globalization-invariant mode** (`InvariantGlobalization=true`) drops ICU to shrink container images and enable AOT — but then all culture-aware comparison and formatting silently degrades to invariant. Fine for a machine-to-machine service, wrong for anything user-facing.
- **`ArrayPool<byte>`-backed reads**: `stream.ReadAsync(Memory<byte>)` with a pooled buffer avoids per-read allocations in high-throughput paths — pair with `ArrayPool<T>.Shared.Rent`/`Return` in a `finally` ([13-MemoryAndGC.md](13-MemoryAndGC.md)).
- **`FileShare` and file locking differ across platforms** — Windows enforces sharing modes, Unix largely advisory. Cross-platform code should not rely on the OS to serialize writers.

→ Deeper: [`../13-IO/`](../15-IO/README.md) · Related: [25-Fundamentals-Strings.md](25-Fundamentals-Strings.md), [26-Reflection-Metaprogramming.md](26-Reflection-Metaprogramming.md)
