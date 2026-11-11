# 25 — Fundamentals: Strings, Parameters, Exceptions — Coding Questions

> Predict the output / find the bug. Cover the answer, decide, then reveal. (Concepts: [25-Fundamentals-Strings.md](25-Fundamentals-Strings.md))

---

### Q1 — What's the output?
```csharp
string s = "hello";
string t = s;
t += " world";
Console.WriteLine(s);
```
<details><summary>Answer</summary>

**`hello`**. `string` is a reference type but **immutable** — `t += ...` allocates a *new* string and rebinds `t`; `s` still points at the original. (With a mutable class, mutating through `t` *would* be visible through `s`.)
</details>

---

### Q2 — Find the no-op
```csharp
string name = "  Alice  ";
name.Trim();
Console.WriteLine($"[{name}]");
```
<details><summary>Answer</summary>

**`[  Alice  ]`**. Every `string` method **returns a new string** and cannot modify the original. The return value is discarded here. **Fix:** `name = name.Trim();`. Same trap applies to `Replace`, `ToUpper`, `Substring`, `PadLeft`, …
</details>

---

### Q3 — Reference equality and interning
```csharp
string a = "hello";
string b = "hello";
string c = new string("hello".ToCharArray());
Console.WriteLine(a == b);
Console.WriteLine(ReferenceEquals(a, b));
Console.WriteLine(c == a);
Console.WriteLine(ReferenceEquals(c, a));
```
<details><summary>Answer</summary>

**`True`, `True`, `True`, `False`**. `==` on strings compares **content** every time. `a` and `b` are the *same object* because identical **literals are interned**. `c` is built at runtime, so it is not interned — equal content, different reference. Never rely on interning for logic.
</details>

---

### Q4 — Pass a reference type
```csharp
static void A(List<int> list) { list.Add(1); }
static void B(List<int> list) { list = new List<int> { 99 }; }

var l = new List<int>();
A(l);
B(l);
Console.WriteLine(string.Join(",", l));
```
<details><summary>Answer</summary>

**`1`**. `A` **mutates the object** both variables point at → the caller sees the `Add`. `B` **reassigns its own copy of the reference** → the caller's variable is untouched. This is why "reference types are passed by reference" is wrong: the *reference* is passed **by value**. Adding `ref` to `B`'s parameter would make the reassignment stick.
</details>

---

### Q5 — The stack trace bug
```csharp
try { Level3(); }
catch (Exception ex) { throw ex; }     // (a)
// vs
catch (Exception)    { throw; }        // (b)
```
<details><summary>Answer</summary>

**(a) resets the stack trace** — the exception now appears to originate at the `throw ex;` line, and everything below `Level3` is lost, making the bug much harder to find. **(b) `throw;` preserves** the original trace. If you need to add context, wrap instead: `throw new ProcessingException("while doing X", ex);`.
</details>

---

### Q6 — try / finally / return ordering
```csharp
static int F() {
    int x = 1;
    try { return x; }
    finally { x = 99; }
}
Console.WriteLine(F());
```
<details><summary>Answer</summary>

**`1`**. The return value is **computed and copied** to the return slot *before* `finally` runs, so mutating the local afterwards has no effect. (Had `x` been a mutable *object*, changes made in `finally` **would** be visible — the copied reference points at the same object.)
</details>

---

### Q7 — Spot the O(N²)
```csharp
string result = "";
for (int i = 0; i < 100_000; i++)
    result += i.ToString();
```
<details><summary>Answer</summary>

Each `+=` allocates a **new string and copies everything so far** → ~100,000 allocations and O(N²) total copying, with severe GC pressure (later strings land on the **Large Object Heap**). **Fix:** `StringBuilder` — a doubling `char[]`, amortized O(1) per append. For a fixed small number of parts, `$"..."` or `string.Join` is better than either.
</details>

---

### Q8 — const across assemblies (senior)
```csharp
// In library v1:   public const int MaxRetries = 3;
// Library ships v2: public const int MaxRetries = 5;
// The consuming app is NOT recompiled. What does it use?
```
<details><summary>Answer</summary>

**`3`** — the old value. `const` is evaluated at compile time and **baked into the calling assembly's IL**; swapping the DLL changes nothing. **Fix:** `public static readonly int MaxRetries = 5;` — read at runtime, so it versions correctly. The identical hazard applies to **optional parameter defaults**, which are also copied into call sites.
</details>

---

### Q9 — Length of an emoji
```csharp
string e = "😀";
Console.WriteLine(e.Length);
Console.WriteLine(e.Substring(0, 1));
```
<details><summary>Answer</summary>

**`2`**, then a lone **high surrogate** (renders as `?`/tofu). `char` is a **UTF-16 code unit**; U+1F600 is outside the BMP so it needs a surrogate pair. `Length` counts code units, not characters — naive `Substring`/truncation **splits the pair and corrupts the text**. Use `StringInfo.GetTextElementEnumerator` or `EnumerateRunes` when you need real characters.
</details>

---

### Q10 — Which exception is caught, and does the stack unwind?
```csharp
try { throw new InvalidOperationException("boom"); }
catch (Exception ex) when (Log(ex)) { Console.WriteLine("filtered"); }
catch (InvalidOperationException)   { Console.WriteLine("caught"); }

static bool Log(Exception e) { Console.WriteLine("logging"); return false; }
```
<details><summary>Answer</summary>

```
logging
caught
```
The **filter runs first** and prints, but returns `false`, so that arm is skipped and the next matching `catch` wins. The key detail: exception **filters run in the first pass** of two-pass exception handling — *before* any unwinding — so the original stack is still intact when `Log` runs. That is why `when (Log(ex))` is the idiomatic "log without catching" trick, and why filters give better debugging than catch-log-rethrow.
</details>
