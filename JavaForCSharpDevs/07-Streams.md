# 07 — Streams (Java's LINQ)

> Maps to C# [06-LINQ](../06-LINQ/README.md). The Stream API is Java's LINQ-to-objects. There is **no query syntax** and **no `IQueryable`**.

---

## ⚡ TL;DR

1. **`stream()` first.** Collections aren't streams. You call `.stream()` to get one, run intermediate ops, then a **terminal** op. A stream is **single-use** — consume it once.
2. **Method names differ:** `Where→filter`, `Select→map`, `SelectMany→flatMap`, `OrderBy→sorted`, `GroupBy→collect(groupingBy)`, `ToList→toList()`.
3. **No query (comprehension) syntax.** There's no `from x in xs where ... select ...` — only the fluent/method form.
4. **`Collectors` do the heavy lifting** for grouping, joining, partitioning, and `toMap`. This is the part with no direct LINQ analog.
5. **No `IQueryable`/expression trees** → no LINQ-to-SQL. Database queries come from Spring Data method names or `@Query`, not streams. (See [06-Lambdas](06-Lambdas-FunctionalInterfaces.md).)
6. **Primitive streams** (`IntStream`/`LongStream`/`DoubleStream`) avoid boxing and add `sum()`/`average()`/`range()`.

---

## C# → Java mapping

| LINQ | Stream |
|---|---|
| `xs.Where(p)` | `xs.stream().filter(p)` |
| `.Select(f)` | `.map(f)` |
| `.SelectMany(f)` | `.flatMap(x -> ...stream())` |
| `.OrderBy(k)` | `.sorted(Comparator.comparing(k))` |
| `.OrderByDescending(k)` | `.sorted(Comparator.comparing(k).reversed())` |
| `.ThenBy(k2)` | `.sorted(comparing(k).thenComparing(k2))` |
| `.GroupBy(k)` | `.collect(groupingBy(k))` |
| `.Distinct()` | `.distinct()` |
| `.Take(n)` / `.Skip(n)` | `.limit(n)` / `.skip(n)` |
| `.First()` | `.findFirst().orElseThrow()` |
| `.FirstOrDefault()` | `.findFirst().orElse(null)` |
| `.Single()` | *(no direct)* — `reduce`/collect + size check |
| `.Any(p)` / `.All(p)` | `.anyMatch(p)` / `.allMatch(p)` |
| `.Count()` | `.count()` (returns `long`) |
| `.Sum()` / `.Average()` | `.mapToInt(..).sum()` / `.average()` |
| `.Min()` / `.Max()` | `.min(cmp)` / `.max(cmp)` (return `Optional`) |
| `.Aggregate(seed, f)` | `.reduce(seed, f)` |
| `.ToList()` | `.toList()` (Java 16+, immutable) |
| `.ToArray()` | `.toArray(T[]::new)` |
| `.ToDictionary(k, v)` | `.collect(toMap(k, v))` |
| `.Contains(x)` | `.anyMatch(e -> e.equals(x))` |
| `.Reverse()` | *(none)* — sort with reversed comparator or collect+reverse |
| `string.Join(",", xs)` | `xs.stream().collect(joining(","))` |
| `Enumerable.Range(0, n)` | `IntStream.range(0, n)` |

---

## ✅ Same as C#

- **Deferred / lazy execution.** Intermediate ops (`filter`, `map`) do nothing until a terminal op (`collect`, `forEach`, `count`) runs — exactly like LINQ.
- Pipelines read top-to-bottom and fuse into a single pass.
- `Optional<T>` plays the role of "maybe a value" for `findFirst`, `min`, `max`, `reduce`.
- Parallelism is one call away (`parallelStream()` ≈ `AsParallel()`).

---

## 🔀 Key differences

### 1. You must call `.stream()`, and a stream is single-use

```csharp
// C# — IEnumerable<T> IS the queryable thing; you can enumerate it repeatedly
var adults = people.Where(p => p.Age >= 18);
var count = adults.Count();
var list  = adults.ToList();   // fine, re-enumerates
```

```java
// Java — a Stream is a one-shot pipeline
var adults = people.stream().filter(p -> p.age() >= 18);
long count = adults.count();
List<Person> list = adults.toList();   // ❌ IllegalStateException: stream already operated upon
```

Re-create the stream each time, or materialize once into a `List`. Collections are
re-streamable; `Stream` objects are not.

### 2. No query syntax — only the fluent form

C# offers both. Java offers only the method form (which is LINQ's method syntax anyway):

```csharp
// C# query syntax — NO Java equivalent
var q = from p in people
        where p.Age >= 18
        orderby p.Name
        select p.Name;
```

```java
// Java — the only form
List<String> q = people.stream()
        .filter(p -> p.age() >= 18)
        .sorted(Comparator.comparing(Person::name))
        .map(Person::name)
        .toList();
```

### 3. Grouping & `toMap` go through `Collectors`

The single biggest "new vocabulary" item. `import static java.util.stream.Collectors.*;`

```java
// GroupBy -> Map<K, List<V>>
Map<Dept, List<Employee>> byDept =
    emps.stream().collect(groupingBy(Employee::dept));

// GroupBy + aggregate (downstream collector) -> Map<K, aggregate>
Map<Dept, Long> countByDept =
    emps.stream().collect(groupingBy(Employee::dept, counting()));
Map<Dept, Double> avgSalary =
    emps.stream().collect(groupingBy(Employee::dept, averagingDouble(Employee::salary)));

// ToDictionary -> toMap(keyFn, valueFn)   (throws on duplicate key unless you pass a merge fn)
Map<String, Employee> byId =
    emps.stream().collect(toMap(Employee::id, e -> e));
Map<String, Employee> byName =
    emps.stream().collect(toMap(Employee::name, e -> e, (a, b) -> a));  // keep first on clash

// partitioningBy -> Map<Boolean, List<T>>
Map<Boolean, List<Employee>> partitioned =
    emps.stream().collect(partitioningBy(e -> e.salary() > 100_000));

// joining -> like string.Join
String csv = emps.stream().map(Employee::name).collect(joining(", ", "[", "]"));
```

### 4. Primitive streams avoid boxing and add numeric ops

`Stream<Integer>` has no `.sum()`. You map to a primitive stream first:

```java
int total = emps.stream().mapToInt(Employee::age).sum();
OptionalDouble avg = emps.stream().mapToInt(Employee::age).average();
IntSummaryStatistics stats = emps.stream().mapToInt(Employee::age).summaryStatistics();
// stats.getMin(), getMax(), getAverage(), getSum(), getCount()

int[] squares = IntStream.range(1, 6).map(x -> x * x).toArray();   // [1,4,9,16,25]
```

`IntStream`/`LongStream`/`DoubleStream` exist precisely because generics can't hold
primitives (type erasure — see [05-Generics](05-Generics.md)).

### 5. `Optional` replaces `FirstOrDefault`'s null

```csharp
var first = people.FirstOrDefault(p => p.Age > 99);   // null if none
```

```java
Optional<Person> first = people.stream().filter(p -> p.age() > 99).findFirst();
Person p = first.orElse(null);
Person q = first.orElseThrow();                  // NoSuchElementException if empty
first.ifPresent(x -> System.out.println(x.name()));
String name = first.map(Person::name).orElse("none");
```

### 6. Terminal-only side effects, generators, and `reduce`

```java
people.stream().forEach(System.out::println);     // like ForEach (but no List.ForEach laziness)

// infinite/generated streams (like a generator)
Stream.iterate(1, x -> x * 2).limit(10).toList();          // powers of two
Stream.generate(Math::random).limit(5).toList();
IntStream.rangeClosed(1, 100).sum();

// reduce / Aggregate
int product = nums.stream().reduce(1, (a, b) -> a * b);
```

### 7. No `IQueryable` → DB queries are not streams

You cannot write `repo.stream().where(...)` and have it hit the database. Streams run
**in memory**. For data access you express the query elsewhere (Spring Data JPA):

```java
// Spring Data — query derived from the METHOD NAME, no lambda/expression tree
List<Employee> findByDeptAndSalaryGreaterThan(Dept dept, double salary);

// or an explicit query string
@Query("select e from Employee e where e.salary > :min")
List<Employee> highEarners(double min);
```

Pulling everything into memory and *then* streaming is the classic N+1 / over-fetch trap.
(See [Spring/03-SpringData-JPA](Spring/03-SpringData-JPA.md).)

---

## 🪤 Traps for C# developers

- **Streams are single-use** — "stream has already been operated upon" is the #1 surprise. Materialize to `List` if you need it twice.
- **`Stream<Integer>` has no `sum()`** — map to `IntStream` first (`mapToInt`).
- **`toMap` throws on duplicate keys** — pass a merge function. `ToDictionary` throws too, but people forget here.
- **`count()` returns `long`,** not `int`.
- **`.toList()` is immutable** (Java 16+) — calling `.add()` on it throws. Use `.collect(toCollection(ArrayList::new))` for a mutable list.
- **`forEach` order isn't guaranteed on parallel streams** — use `forEachOrdered` if order matters.
- **No `.Single()`** — there's no built-in "exactly one or throw."
- **`peek` is for debugging only** — don't use it for side effects in production logic.
- **`parallelStream()` shares the common ForkJoinPool** — a blocking task inside can starve the whole app. Don't parallelize I/O-bound work this way.
- **No deferred DB translation** — streaming a JPA result set still fetched everything first.

---

## 🎯 Idiom shift

- `static import java.util.stream.Collectors.*` so `groupingBy`/`toMap`/`joining` read cleanly.
- Think "**`.stream()` → intermediate ops → one terminal op**" and never reuse a stream.
- Use **`Optional`** as the return type for "might be absent," not `null`.
- Drop to **primitive streams** for numeric aggregation.
- For data access, stop reaching for query operators — express it as a Spring Data repository method or `@Query`.

→ Next: [08-Collections.md](08-Collections.md)
