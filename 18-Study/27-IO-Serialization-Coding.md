# 27 — I/O, Serialization, Encoding & Globalization — Coding Questions

> Predict the output / find the bug. Cover the answer, decide, then reveal. (Concepts: [27-IO-Serialization.md](27-IO-Serialization.md))

---

### Q1 — Why is `Name` null?
```csharp
class Order { public string Name { get; set; } = ""; }

var json = """{ "name": "widget" }""";
var o = JsonSerializer.Deserialize<Order>(json);
Console.WriteLine($"[{o!.Name}]");
```
<details><summary>Answer</summary>

**`[]`** — empty. `System.Text.Json` is **case-sensitive by default**, so `"name"` never binds to `Name`. No exception is thrown; the property is simply never set. **Fix:** `new JsonSerializerOptions { PropertyNameCaseInsensitive = true }`, or a camelCase naming policy, or `JsonSerializerDefaults.Web` (which ASP.NET Core already uses — which is why this bug usually shows up only in a console app or a unit test).
</details>

---

### Q2 — Find the performance bug
```csharp
public string ToJson<T>(T value) =>
    JsonSerializer.Serialize(value, new JsonSerializerOptions {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    });
```
<details><summary>Answer</summary>

A **new `JsonSerializerOptions` per call**. The options object caches the reflection-derived metadata for every type it has seen; a fresh instance means the serializer re-reflects over the entire object graph on **every single call** — often a 10–100× slowdown plus heavy allocation. **Fix:** hoist it to a `static readonly` field. (It is thread-safe, and it becomes immutable after first use precisely because of that cache.)
</details>

---

### Q3 — The classic culture bug
```csharp
// Written on a machine with CurrentCulture = de-DE
double d = 1234.56;
File.WriteAllText("data.txt", d.ToString());

// Read back on a machine with CurrentCulture = en-US
double back = double.Parse(File.ReadAllText("data.txt"));
Console.WriteLine(back);
```
<details><summary>Answer</summary>

**`123456`** — silent data corruption. German formats the value as `"1234,56"` (comma decimal separator); US parsing treats `,` as a **thousands separator** and happily returns a number 100× too large, with no exception. **Fix:** `InvariantCulture` on both sides for anything persisted or transmitted. Rule: *invariant for machines, current for humans.*
</details>

---

### Q4 — Why are these different?
```csharp
Console.WriteLine("héllo".Length);
Console.WriteLine(Encoding.UTF8.GetBytes("héllo").Length);
Console.WriteLine(Encoding.Unicode.GetBytes("héllo").Length);
```
<details><summary>Answer</summary>

**`5`**, **`6`**, **`10`**. `Length` counts **UTF-16 code units** (5 chars). UTF-8 encodes `é` as **2 bytes** and the ASCII letters as 1 each → 6. `Encoding.Unicode` is UTF-16LE → 2 bytes per code unit → 10. Character count, `Length`, and byte count are three different numbers — never size a buffer with `s.Length` for a byte operation.
</details>

---

### Q5 — Find the corruption
```csharp
using var writer = new StreamWriter("out.txt");   // default encoding
writer.Write("hello");
// ... program continues, no explicit close
Process.Start("parser.exe", "out.txt");
```
<details><summary>Answer</summary>

**Two bugs.** (1) The `using` scope ends at the end of the enclosing block — the file may still be **buffered and unflushed** when `parser.exe` opens it, so it reads a truncated or empty file. (2) `StreamWriter`'s default UTF-8 encoding **emits a BOM** (`EF BB BF`), which many parsers, shells, and diff tools choke on. **Fix:** dispose/flush before handing the file off, and use `new UTF8Encoding(encoderShouldEmitUTF8Identifier: false)`.
</details>

---

### Q6 — Use-after-dispose
```csharp
static JsonElement GetRoot(string json) {
    using var doc = JsonDocument.Parse(json);
    return doc.RootElement;
}
var root = GetRoot("""{"a":1}""");
Console.WriteLine(root.GetProperty("a"));
```
<details><summary>Answer</summary>

**Undefined behaviour** — garbage data or an exception. `JsonDocument` rents its backing buffer from an **array pool** and returns it on dispose; the `JsonElement` is only a view over that buffer, so it dangles once the document is disposed. **Fix:** `return doc.RootElement.Clone();`, or extract the values you need before leaving the `using`.
</details>

---

### Q7 — The Turkish-I
```csharp
CultureInfo.CurrentCulture = new CultureInfo("tr-TR");
string input = "FILE";
Console.WriteLine(input.ToLower() == "file");
```
<details><summary>Answer</summary>

**`False`**. In Turkish, the lowercase of `I` is the dotless **`ı`**, not `i` — so `"FILE".ToLower()` is `"fıle"`. This has broken real authentication and file-extension checks. **Fix:** never case-fold to compare. Use `string.Equals(a, b, StringComparison.OrdinalIgnoreCase)`; if you must fold, use `ToUpperInvariant` (upper-casing is the safer direction).
</details>

---

### Q8 — Why doesn't this round-trip?
```csharp
class Point { public int X { get; init; } public int Y; }

var json = JsonSerializer.Serialize(new Point { X = 1, Y = 2 });
Console.WriteLine(json);
```
<details><summary>Answer</summary>

**`{"X":1}`** — `Y` is missing. `System.Text.Json` serializes **public properties only**, never fields. (`X` is fine — `init` is a real setter as far as STJ is concerned.) **Fix:** make `Y` a property, add `[JsonInclude]` to the field, or set `IncludeFields = true` in the options. Newtonsoft would have included it, which is why this bites during migrations.
</details>

---

### Q9 — Is this actually async?
```csharp
using var fs = new FileStream("big.dat", FileMode.Open);
var buffer = new byte[1 << 20];
await fs.ReadAsync(buffer);
```
<details><summary>Answer</summary>

**It compiles and awaits, but the I/O is not truly asynchronous.** Unless the `FileStream` is constructed with `useAsync: true` (or `FileOptions.Asynchronous`), .NET performs a **blocking** read on a thread-pool thread and returns a completed task — so you pay the async machinery and still block a pool thread. **Fix:** `new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, bufferSize: 4096, useAsync: true)`. Under load this is a genuine thread-pool starvation source ([10-AsyncAwait.md](10-AsyncAwait.md)).
</details>

---

### Q10 — Serializing an EF entity (senior)
```csharp
var order = await db.Orders.Include(o => o.Customer).FirstAsync();
// Customer has a List<Order> Orders back-reference
return JsonSerializer.Serialize(order);
```
<details><summary>Answer</summary>

**Throws `JsonException`: a possible object cycle was detected.** `Order → Customer → Orders → Order …` is a navigation cycle, and STJ refuses by default (Newtonsoft would loop until stack overflow without `ReferenceLoopHandling`). Quick fix: `ReferenceHandler.IgnoreCycles`. Real fix: **do not serialize entities** — project to a DTO (`Select(o => new OrderDto { … })`), which also stops you leaking columns and triggering lazy loads mid-serialization ([17-EFCore.md](17-EFCore.md)).
</details>
