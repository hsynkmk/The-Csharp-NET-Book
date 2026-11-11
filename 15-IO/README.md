# Chapter 15 — I/O, Serialization & Globalization

> Files, streams, pipelines, JSON, XML, encodings, and globalization. Everything that crosses the boundary between your program and the outside world.

**Prerequisites**: Chapters 02 (OOP), 09 (Memory).

**Time to read**: ~6-8 hours.

---

## What's in this chapter

| File | What it covers |
|---|---|
| [01-FileSystem.md](01-FileSystem.md) | The I/O stack at a glance; `File`, `Directory`, `Path`, `FileInfo`/`DirectoryInfo`, async I/O, atomic writes, cross-platform filesystem behavior. |
| [02-Streams.md](02-Streams.md) | `Stream` base class, `FileStream`, `MemoryStream`, `BufferedStream`, async I/O, `RandomAccess`, memory-mapped files, ownership. |
| [03-Pipelines.md](03-Pipelines.md) | `System.IO.Pipelines`, `PipeReader`/`PipeWriter`, socket framing with `SequenceReader<byte>`, when (not) to use pipelines. |
| [04-TextReadersWriters.md](04-TextReadersWriters.md) | `StreamReader`/`StreamWriter`, `StringReader`/`StringWriter`, encoding traps, `Regex` here too. |
| [05-SystemTextJson.md](05-SystemTextJson.md) | `JsonSerializer`, `JsonNode`/`JsonDocument`, options, naming policies, custom converters, source-generated serialization. |
| [06-XmlAndYaml.md](06-XmlAndYaml.md) | `XDocument` / LINQ to XML, `XmlSerializer`, `DataContractSerializer`, third-party YAML options. |
| [07-Encoding.md](07-Encoding.md) | `Encoding` class, UTF-8 vs UTF-16, legacy code pages, `u8` literals, BOM, decoding errors. |
| [08-Globalization.md](08-Globalization.md) | ICU, `CultureInfo`/`RegionInfo`, invariant culture, parsing dates and numbers across locales, normalization, invariant mode. |
| [09-ChoosingASerializer.md](09-ChoosingASerializer.md) | JSON vs XML vs Protobuf/MessagePack/MemoryPack; why `BinaryFormatter` is gone; secure deserialization; AOT. |
| [Questions.md](Questions.md) | ~20 questions. |
| [Coding.md](Coding.md) | ~12 problems: streaming large JSON, atomic file write, custom JSON converter. |

→ Begin: [01-FileSystem.md](01-FileSystem.md)
