# 08 — Collections

> Maps to C# [07-Collections](../07-Collections/README.md). Same data structures, different names, and **`equals`/`hashCode` is a hand-written contract**.

---

## ⚡ TL;DR

1. **Interfaces vs implementations are split explicitly:** you code to `List`/`Map`/`Set`/`Deque` and instantiate `ArrayList`/`HashMap`/`HashSet`/`ArrayDeque`. (Like `IList<T>` vs `List<T>`, but the convention is much stronger.)
2. **`Dictionary` → `HashMap`, `List` → `ArrayList`, `HashSet` → `HashSet`** — but the *interface* names are `Map`, `List`, `Set`.
3. **Equality is `equals(Object)` + `hashCode()`** that you override together by contract — there's no `IEquatable<T>` / `GetHashCode` split, and **records auto-generate both**.
4. **Ordering is `Comparable<T>` (natural) + `Comparator<T>` (external)** — direct analogs of `IComparable<T>` / `IComparer<T>`, with fluent builders.
5. **No `SortedDictionary`/`SortedSet` by name** → `TreeMap`/`TreeSet`. **No `Stack<T>` class to prefer** → use `ArrayDeque`.
6. **Immutable factories:** `List.of(...)`, `Map.of(...)`, `Set.of(...)` — and they reject `null` elements.

---

## C# → Java mapping

| C# | Java interface | Java impl |
|---|---|---|
| `List<T>` | `List<T>` | `ArrayList<T>` |
| `T[]` | — | `T[]` (or `Arrays.asList`) |
| `Dictionary<K,V>` | `Map<K,V>` | `HashMap<K,V>` |
| `SortedDictionary<K,V>` | `SortedMap<K,V>`/`NavigableMap` | `TreeMap<K,V>` |
| `HashSet<T>` | `Set<T>` | `HashSet<T>` |
| `SortedSet<T>` | `SortedSet`/`NavigableSet` | `TreeSet<T>` |
| `LinkedList<T>` | `List`/`Deque` | `LinkedList<T>` |
| `Queue<T>` | `Queue<T>`/`Deque<T>` | `ArrayDeque<T>` |
| `Stack<T>` | `Deque<T>` | `ArrayDeque<T>` (push/pop/peek) |
| `PriorityQueue<E,P>` | `Queue<E>` | `PriorityQueue<E>` (comparator-based) |
| `ConcurrentDictionary` | `ConcurrentMap` | `ConcurrentHashMap` |
| `ReadOnlyCollection`/`ImmutableList` | `List` | `List.copyOf(..)` / `List.of(..)` |
| `IEnumerable<T>` | `Iterable<T>` | — |
| `IReadOnlyList<T>` | `List` (by convention) | — |
| `KeyValuePair<K,V>` | `Map.Entry<K,V>` | — |
| `IComparable<T>` | `Comparable<T>` | — |
| `IComparer<T>` | `Comparator<T>` | — |
| `IEquatable<T>` + `GetHashCode` | `equals`/`hashCode` (from `Object`) | — |

---

## ✅ Same as C#

- The data structures and their Big-O are the same: `ArrayList`≈`List<T>` (amortized O(1) add, O(1) index), `HashMap`≈`Dictionary` (O(1) avg), `TreeMap` (O(log n)).
- `foreach` works on anything `Iterable` (`for (var x : items)`).
- Capacity/initial-size constructors exist (`new ArrayList<>(100)`, `new HashMap<>(64)`).
- Concurrent variants exist for thread-safe access.

---

## 🔀 Key differences

### 1. Program to the interface, instantiate the implementation

```csharp
// C# — common to use the concrete type directly
var list = new List<string>();
var map  = new Dictionary<string,int>();
```

```java
// Java — strongly idiomatic to declare the interface type
List<String> list = new ArrayList<>();
Map<String,Integer> map = new HashMap<>();
Set<String> set = new HashSet<>();
Deque<String> stack = new ArrayDeque<>();
```

The `<>` "diamond" infers the type args (like target-typed `new()` in C#).

### 2. `equals` / `hashCode` is a contract you implement together

C# splits this into `IEquatable<T>.Equals`, `object.Equals`, `==`, and `GetHashCode`.
Java has just two methods inherited from `Object`, and the **contract** is: equal objects
must return equal hash codes. Get it wrong and `HashMap`/`HashSet` silently misbehave.

```java
// Java — the manual way (pre-records)
final class Point {
    final int x, y;
    Point(int x, int y) { this.x = x; this.y = y; }

    @Override public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof Point p)) return false;   // pattern instanceof (Java 16+)
        return x == p.x && y == p.y;
    }
    @Override public int hashCode() { return Objects.hash(x, y); }
}
```

```java
// Java — records do it for you (the usual choice now)
record Point(int x, int y) {}   // equals, hashCode, toString auto-generated
```

This mirrors C# records, but in Java **any** key type in a `HashMap`/`HashSet` must honor
the contract — a plain class with default identity equality will treat every instance as
distinct. (See [04-TypeSystem](04-TypeSystem.md) on records and value semantics.)

### 3. Sorting: `Comparable` (natural) and `Comparator` (external)

```java
// Natural ordering — implement Comparable<T> (like IComparable<T>)
record Money(BigDecimal amount) implements Comparable<Money> {
    public int compareTo(Money o) { return amount.compareTo(o.amount); }
}

// External ordering — Comparator (like IComparer<T>), with fluent builders
List<Person> people = ...;
people.sort(Comparator.comparing(Person::lastName)
                      .thenComparing(Person::firstName)
                      .reversed());

people.sort(Comparator.comparingInt(Person::age));            // primitive, no boxing
people.sort(Comparator.comparing(Person::nickname,
                                 Comparator.nullsFirst(Comparator.naturalOrder())));
```

`Collections.sort(list)` and `list.sort(cmp)` sort in place; `stream().sorted(cmp)` returns
a sorted stream (see [07-Streams](07-Streams.md)).

### 4. Maps: iteration and the convenience methods

```java
Map<String,Integer> counts = new HashMap<>();

// upsert patterns
counts.merge("a", 1, Integer::sum);          // add-or-increment (no TryGetValue dance)
counts.computeIfAbsent("b", k -> new ...);   // get-or-create
counts.putIfAbsent("c", 0);
counts.getOrDefault("d", 0);                 // like TryGetValue with default

// iterate entries (KeyValuePair -> Map.Entry)
for (Map.Entry<String,Integer> e : counts.entrySet()) {
    System.out.println(e.getKey() + "=" + e.getValue());
}
counts.forEach((k, v) -> System.out.println(k + "=" + v));
```

`merge` and `computeIfAbsent` are nicer than C#'s `TryGetValue`/`ContainsKey` two-step —
learn them early.

### 5. Stack & Queue: prefer `ArrayDeque`

```java
Deque<Integer> stack = new ArrayDeque<>();
stack.push(1); stack.push(2);
int top = stack.pop();      // 2   (LIFO)

Deque<Integer> queue = new ArrayDeque<>();
queue.offer(1); queue.offer(2);
int head = queue.poll();    // 1   (FIFO)
```

The legacy `java.util.Stack` exists but is discouraged (it's synchronized and extends
`Vector`). Use `ArrayDeque` for both stack and queue roles.

### 6. Immutable & unmodifiable collections

```java
List<Integer> a = List.of(1, 2, 3);          // immutable, throws on add(); rejects null
Map<String,Integer> m = Map.of("x", 1, "y", 2);
Set<String> s = Set.of("a", "b");

List<Integer> copy = List.copyOf(existing);  // immutable snapshot
List<Integer> view = Collections.unmodifiableList(existing);  // read-only VIEW (still backed by source)
```

`List.of` ≈ `ImmutableList`; `Collections.unmodifiableList` ≈ `ReadOnlyCollection` (a view,
not a copy). Note both **reject `null`** elements (a difference from `new ArrayList<>()`).

---

## 🪤 Traps for C# developers

- **Forgetting `equals`/`hashCode`** on a `HashMap`/`HashSet` key → lookups miss, duplicates sneak in. Use a `record` for keys.
- **Mutating an object after using it as a `HashSet`/`HashMap` key** changes its hash bucket → it "disappears." Keys must be effectively immutable.
- **`List.of(...)` is immutable** — `add`/`remove` throw `UnsupportedOperationException`.
- **`Arrays.asList(arr)` is fixed-size** — you can `set` but not `add`/`remove`; wrap in `new ArrayList<>(...)` for a growable copy.
- **`null` keys/values:** `HashMap` allows one `null` key; `TreeMap`/`ConcurrentHashMap` and `Map.of`/`List.of` do **not**.
- **`map.get(missing)` returns `null`,** not an exception — and on a `Map<K,Integer>` that auto-unboxes to a `NullPointerException`. Use `getOrDefault`.
- **`size()` is a method,** not a `Count` property; `length` is only for arrays; `String` uses `length()`.
- **Iterating while modifying** throws `ConcurrentModificationException` — use `Iterator.remove()` or `removeIf(predicate)`.
- **`Stack`/`Vector`/`Hashtable` are legacy** — don't reach for them out of name familiarity.
- **`==` compares references, not contents** — always use `.equals()` for value comparison (see [02-Fundamentals](02-Fundamentals.md)).

---

## 🎯 Idiom shift

- Declare variables as the **interface** (`List`, `Map`, `Set`, `Deque`); pick the impl at `new`.
- Make every map/set **key a `record`** (or otherwise override `equals`/`hashCode`).
- Learn **`merge` / `computeIfAbsent` / `getOrDefault`** instead of `ContainsKey`+`TryGetValue`.
- Use **`ArrayDeque`** for stacks and queues; never `java.util.Stack`.
- Build comparators fluently with **`Comparator.comparing(...).thenComparing(...)`**.
- Use **`List.of`/`Map.of`/`Set.of`** for small constants and `copyOf` for defensive snapshots.

→ Next: [09-Concurrency.md](09-Concurrency.md)
