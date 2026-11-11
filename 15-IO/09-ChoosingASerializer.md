# Choosing a Serializer (and Deserializing Safely)

## What it is

**Serialization** turns in-memory objects into a portable representation (JSON, XML, a binary format) for storage or transmission. **Deserialization** reverses it. .NET has several serializers with very different trade-offs. This file is the **decision guide**: which serializer for which job, the security rules that apply to all of them, and the AOT story. The mechanics live in the dedicated files:

- System.Text.Json in depth → [05-SystemTextJson.md](05-SystemTextJson.md)
- XML (LINQ to XML, `XmlSerializer`) and YAML → [06-XmlAndYaml.md](06-XmlAndYaml.md)

## Why it exists

Serialization is everywhere: HTTP APIs, message queues, caches, configuration, files, inter-process calls. Choosing the wrong serializer costs you performance (allocation-heavy reflection), portability (a .NET-only binary format in a polyglot system), AOT compatibility (reflection), or **security**. Insecure deserialization is a classic remote-code-execution vector, and one reason `BinaryFormatter` was removed from .NET.

---

## The landscape

| Serializer | Format | Contract model | AOT-safe | Typical use |
|---|---|---|---|---|
| **System.Text.Json** (built in) | JSON (UTF-8) | public properties, attributes; source generator | **yes** (with source generation) | the default for APIs, config, files, messages |
| Newtonsoft.Json (NuGet) | JSON | very flexible, reflection | no | legacy code and features STJ lacks |
| `XmlSerializer` (built in) | XML | opt-out (all public read/write members) | limited | SOAP, legacy systems, document formats |
| `DataContractSerializer` (built in) | XML | opt-in (`[DataContract]`/`[DataMember]`) | limited | WCF-era interop |
| **protobuf-net / Google.Protobuf** | Protocol Buffers | schema (`.proto`) or attributes | yes (Google.Protobuf codegen) | gRPC, cross-language binary |
| **MessagePack-CSharp** | MessagePack | attributes / contractless; source generator | yes (with source generation) | compact, fast binary messages and caches |
| **MemoryPack** | custom binary | source-generated | yes | fastest .NET-to-.NET binary (both ends .NET) |
| ~~`BinaryFormatter`~~ | .NET binary | everything `[Serializable]` | — | **never**: removed from .NET 9+ (security) |

---

## System.Text.Json: the default

STJ is the built-in, high-performance, `Span`/UTF-8-based JSON serializer. It has been the ASP.NET Core default since .NET Core 3.0.

```csharp
record Person(string Name, int Age);

string json = JsonSerializer.Serialize(new Person("Alice", 30), JsonSerializerOptions.Web);  // {"name":"Alice","age":30}
Person? p   = JsonSerializer.Deserialize<Person>(json, JsonSerializerOptions.Web);

// Streams / async for large payloads: constant memory
await JsonSerializer.SerializeAsync(stream, data, options, ct);
await foreach (var item in JsonSerializer.DeserializeAsyncEnumerable<Item>(stream, options, ct))
    Process(item);
```

STJ has four API levels, from convenient to fastest:
1. `JsonSerializer` (objects ↔ JSON),
2. `JsonNode` (a mutable DOM),
3. `JsonDocument`/`JsonElement` (a read-only, pooled DOM; dispose it),
4. `Utf8JsonReader`/`Utf8JsonWriter` (forward-only `ref struct`s).

Two habits matter most:
- **Cache `JsonSerializerOptions`.** Each instance builds a metadata cache, so creating one per call is a classic perf bug.
- **Use source generation** (`JsonSerializerContext`) for AOT, trimming and startup speed.

Full coverage: [05-SystemTextJson.md](05-SystemTextJson.md).

**Newtonsoft.Json** is still everywhere in older code. Migrate to STJ when practical, but watch the behavioral differences:
- STJ is **case-sensitive** by default (the `Web` defaults aren't),
- it doesn't serialize fields unless asked,
- it is stricter about quoted numbers and trailing commas, and
- it has no `TypeNameHandling` (deliberately; see the security section below).

---

## XML: `XmlSerializer` and `DataContractSerializer`

For XML interop (SOAP, legacy systems, standard document formats):

```csharp
// XmlSerializer: opt-out (serializes all public read/write members)
[XmlRoot("person")]
public class Person { [XmlAttribute] public int Id { get; set; } public string Name { get; set; } = ""; }
private static readonly XmlSerializer Serializer = new(typeof(Person));   // CACHE it!

// DataContractSerializer: opt-in (only [DataMember] members), the WCF-era model
[DataContract] public class Order { [DataMember] public int Id { get; set; } }
```

- **Cache `XmlSerializer` instances.** The `new XmlSerializer(Type)` and `(Type, string)` constructors cache their generated code internally. The other overloads (extra types, overrides, root attribute) generate a **new dynamic assembly every time**, which is a memory leak if you call them per request.
- Namespaces are the #1 LINQ-to-XML bug, and **XXE** (external entity expansion) is the #1 XML security bug ([06-XmlAndYaml.md](06-XmlAndYaml.md)). Modern `XmlReader` defaults prohibit DTDs, so keep it that way for untrusted input.

For new APIs prefer JSON. Use XML when an external system demands it.

---

## Binary formats

When JSON is too big or too slow, for example high-throughput internal messaging, large caches or game state, use a modern binary serializer:

```csharp
// MessagePack-CSharp
[MessagePackObject]
public class Order { [Key(0)] public int Id { get; set; } [Key(1)] public decimal Total { get; set; } }
byte[] bytes = MessagePackSerializer.Serialize(order);
Order back   = MessagePackSerializer.Deserialize<Order>(bytes);

// MemoryPack (both ends must be .NET)
[MemoryPackable]
public partial class Order { public int Id { get; set; } public decimal Total { get; set; } }
byte[] bin = MemoryPackSerializer.Serialize(order);
```

- **Protocol Buffers** is schema-first and cross-language, and it's gRPC's wire format ([21-NetworkingHttp/07-gRPC.md](../21-NetworkingHttp/07-gRPC.md)). It's the best choice when other languages are involved.
- **MessagePack** is compact, fast and schema-optional, with good cross-language support.
- **MemoryPack** is the fastest option when both producer and consumer are .NET.

All of these are **safe by design**: the payload can't name arbitrary .NET types to instantiate. They're also much faster and smaller than the old `BinaryFormatter`. Remember that binary formats are **not human-readable**, so debugging and ad-hoc inspection get harder. Version your contracts carefully: keep field numbers and keys stable, and only add new ones.

### `BinaryFormatter` is gone, and never use it

`BinaryFormatter` deserialization lets the **payload choose which types get instantiated**, and that's a well-known remote-code-execution vector ("gadget chains"). The history:
- marked obsolete as an error in .NET 5+ ASP.NET Core and in .NET 8 projects by default,
- **the implementation was removed in .NET 9**: every call throws `PlatformNotSupportedException`,
- an unsupported compatibility package (`System.Runtime.Serialization.Formatters`) exists only to ease migrations.

The same warning applies to `NetDataContractSerializer`, `SoapFormatter`, `LosFormatter` and `ObjectStateFormatter`. Migrate stored `BinaryFormatter` data with a one-off conversion tool. Microsoft publishes `System.Formats.Nrbf` for **safely reading** the old format without instantiating types.

---

## The security rules for all deserialization

**Treat deserialized data as untrusted input.** Vulnerabilities arise when a payload can control which types are created, trigger side effects, or exhaust resources:

1. **Never let the payload choose arbitrary types.** No `BinaryFormatter`. No Newtonsoft `TypeNameHandling.All/Auto` on untrusted data (or, if you must, a strict `SerializationBinder` allow-list). With STJ polymorphism, **allow-list** derived types with `[JsonDerivedType]`. STJ never instantiates unlisted types.
2. **Bound the input.** Set a maximum depth (`JsonSerializerOptions.MaxDepth`, default 64), limit request body sizes (Kestrel's `MaxRequestBodySize`), and cap collection sizes in your own validation. This prevents memory and CPU exhaustion.
3. **Validate after deserializing.** Deserialization can bypass constructors and invariants (setters, `init`, `[JsonConstructor]`). Run domain validation on the result before you trust it.
4. **Don't deserialize into your domain entities directly** from external input. Use DTOs, then map them. Otherwise extra JSON properties can over-post into fields the caller shouldn't control.

```csharp
var untrustedOptions = new JsonSerializerOptions(JsonSerializerOptions.Web)
{
    MaxDepth = 32,                                                      // bound nesting
    UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,       // reject unknown properties (.NET 8+)
};
```

---

## AOT and trimming

Reflection-based serializers discover members at runtime, which **isn't trim- or Native-AOT-safe** ([16-InteropAOT/05-Trimming.md](../16-InteropAOT/05-Trimming.md)). The fix is **source-generated** serializers, where the code is emitted at build time:
- STJ with `JsonSerializerContext` (the ASP.NET Core minimal-API AOT templates do this),
- MessagePack-CSharp and MemoryPack source generators,
- Google.Protobuf `protoc` codegen.

`XmlSerializer` and Newtonsoft.Json aren't AOT-friendly.

---

## Choosing a format

| Format | Pros | Cons | Use for |
|---|---|---|---|
| **JSON (STJ)** | human-readable, web standard, fast, AOT via source generation | larger than binary | APIs, config, most data at rest and in motion |
| **XML** | schemas (XSD), namespaces, comments, mature tooling | verbose, slower | SOAP, legacy systems, document formats |
| **Protobuf** | compact, fast, cross-language, schema evolution rules | not human-readable, needs a schema | gRPC, polyglot binary messaging |
| **MessagePack** | compact, fast, schema-optional | not human-readable | caches, internal messaging |
| **MemoryPack** | fastest, zero-encoding | .NET ↔ .NET only | internal .NET-only high-throughput paths |
| **YAML** | very human-friendly | slow, ambiguous edge cases | human-edited config (CI pipelines, Kubernetes) |

**Default to JSON.** Choose a binary format when you've measured that size or speed matters. Use XML only for existing XML systems. **Never `BinaryFormatter`.**

---

## Common bugs

### Not caching `JsonSerializerOptions` / `XmlSerializer`

Both cache metadata internally. New instances per call either throw away the cache (STJ, which also triggers analyzer CA1869) or leak dynamic assemblies (`XmlSerializer` with non-default constructors).

### STJ case sensitivity on deserialize

STJ is case-sensitive by default, so `{"name":…}` won't bind to `Name` unless you use `PropertyNameCaseInsensitive`, a camelCase policy, or `JsonSerializerOptions.Web`. ASP.NET Core uses the web defaults.

### Fields not serialized by STJ

Only public **properties** are serialized by default. Use `[JsonInclude]` or `IncludeFields = true` for fields.

### Open polymorphism on untrusted data

Newtonsoft `TypeNameHandling` or a custom resolver that accepts any type name in the payload enables RCE gadgets. Allow-list derived types.

### Unbounded untrusted input

With no depth or size limits, a 1 GB or deeply nested payload takes the service down. Bound it at the server and in the serializer.

### Reflection-based serialization under AOT/trimming

Members get trimmed away and serialization silently produces `{}` or throws. Use source generation and fix the `IL2026`/`IL3050` warnings.

### Breaking binary contracts

Renumbering Protobuf fields or changing MessagePack keys makes old payloads unreadable or misread. Only add new fields with new numbers/keys, and never reuse them.

---

## Summary

- **System.Text.Json** is the default: cache options, use **source generation** for AOT/trimming/performance, and stream large payloads.
- **XML** (`XmlSerializer` opt-out, `DataContractSerializer` opt-in) is for interop only. Cache serializers, mind namespaces, keep DTDs prohibited (XXE).
- For binary, use **Protobuf** (cross-language/gRPC), **MessagePack** (compact) or **MemoryPack** (fastest, .NET-only). **`BinaryFormatter` was removed in .NET 9**: never use it.
- **Treat all deserialized data as untrusted**: allow-list polymorphic types, bound depth and size, validate the output, and deserialize into DTOs rather than entities.
- Default to JSON. Choose binary when measurements justify it, and XML when a partner requires it.

→ Back to [Chapter 15 README](README.md)
