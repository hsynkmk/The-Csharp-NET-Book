# Chapter 14 — Base Class Library

> The library that ships with .NET — `System.*`, `System.IO`, `System.Text`, `System.Collections`, `System.Threading`, `System.Net`, and the dozen other namespaces that make up "what you have without NuGet."

**Prerequisites**: comfortable with C# generics, collections, async.

**Time to read**: ~12-16 hours (deep dive across many namespaces).

---

## What's in this chapter

| File | What it covers |
|---|---|
| [03-StringsAndChars.md](../01-Fundamentals/03-StringsAndChars.md) | `String`, `StringBuilder`, `Span<char>`, formatting (composite, interpolated, custom), `string.Create`, interning. |
| [01-Numerics.md](01-Numerics.md) | `Math`, `MathF`, `BigInteger`, `Complex`, `Random`, `RandomNumberGenerator`, `BitConverter`. |
| [13-SpecializedCollections.md](../07-Collections/13-SpecializedCollections.md) | Specialized collections beyond the everyday ones: `Concurrent*`, `Immutable*`, `Frozen*`, `OrderedDictionary`, `BitArray`, `BlockingCollection`. |
| [01-FileSystem.md](../15-IO/01-FileSystem.md) | File, Directory, Path, Stream hierarchy, FileStream, MemoryStream, BufferedStream, pipelines (System.IO.Pipelines). |
| [05-SystemTextJson.md](../15-IO/05-SystemTextJson.md) | System.Text.Json (deep), XmlSerializer, DataContract, binary alternatives. |
| [02-DateTimeAndTime.md](02-DateTimeAndTime.md) | DateTime, DateTimeOffset, TimeSpan, TimeZoneInfo, TimeProvider (.NET 8+), TimeOnly, DateOnly. |
| [08-Globalization.md](../15-IO/08-Globalization.md) | CultureInfo, Encoding, normalization, casing, region-aware ops. |
| [03-Diagnostics.md](03-Diagnostics.md) | Activity, ActivitySource, Meter (System.Diagnostics.Metrics), Process, Stopwatch, EventSource, Debug, Trace. |
| [01-ReflectionBasics.md](../13-Reflection/01-ReflectionBasics.md) | Type, MemberInfo, Activator, dynamic invocation, attribute reading. |
| [01-SystemNet.md](../21-NetworkingHttp/01-SystemNet.md) | `System.Net.*` — HttpClient (briefly; ch 08 covers in depth), DNS, IPAddress, NetworkInterface, Sockets. |
| [04-Cryptography.md](04-Cryptography.md) | System.Security.Cryptography — RNG, hashing, symmetric, asymmetric, HMAC, KDF. |
| [08-Concurrency](../08-Concurrency/README.md) | Beyond Tasks: Channel<T>, ThreadPool, AsyncLocal, ExecutionContext, Volatile, Interlocked. |
| [09-MemoryPerformance](../09-MemoryPerformance/README.md) | Span<T>, Memory<T>, ArrayPool, ReadOnlySequence, ArrayBufferWriter — building blocks for high-perf I/O. |
| [Questions.md](Questions.md) | ~30 drilling questions. |
| [Coding.md](Coding.md) | ~15 problems exercising the BCL. |

---

## Learning objectives

After this chapter you should be able to:
- Pick the right collection for any workload.
- Stream large files with `Pipelines`.
- Configure System.Text.Json for any serialization scenario.
- Generate cryptographically strong random + secure hashes.
- Use `Activity` and `Meter` for OpenTelemetry-compatible observability.
- Reflect (and source-gen-emit) to bridge dynamic and static code.

→ Begin: [03-StringsAndChars.md](../01-Fundamentals/03-StringsAndChars.md)
