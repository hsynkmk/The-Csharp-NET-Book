# 06 — Lambdas & Functional Interfaces

> Maps to C# [05-DelegatesEvents](../05-DelegatesEvents/README.md). Java has lambdas, but **no `delegate` type, no `event` keyword, and no expression trees**.

---

## ⚡ TL;DR

1. **No `delegate` type.** A lambda's type is a **functional interface** — any interface with exactly one abstract method (SAM). `Func`/`Action`/`Predicate` become `Function`/`Consumer`/`Supplier`/`Predicate`.
2. **The arrow is `->`,** not `=>`. Bodies are either an expression or a `{ ... }` block with `return`.
3. **No events.** There is no `event` keyword and no `+=`/`-=` subscription syntax. You hand-roll listener lists or use a library (`PropertyChangeSupport`, Spring events, RxJava).
4. **Captured variables must be *effectively final*.** You cannot mutate a captured local inside a lambda (C# happily lets you).
5. **No expression trees.** A Java lambda is always compiled to bytecode/behavior — you cannot inspect it as data the way `Expression<Func<...>>` allows. (This is why there's no `IQueryable`; see [07-Streams](07-Streams.md).)

---

## C# → Java mapping

| C# | Java |
|---|---|
| `delegate R D(T x);` (custom) | custom `@FunctionalInterface interface D { R apply(T x); }` |
| `Func<R>` | `Supplier<R>` |
| `Func<T,R>` | `Function<T,R>` |
| `Func<T1,T2,R>` | `BiFunction<T1,T2,R>` |
| `Action` | `Runnable` |
| `Action<T>` | `Consumer<T>` |
| `Action<T1,T2>` | `BiConsumer<T1,T2>` |
| `Predicate<T>` | `Predicate<T>` |
| `Func<T,T,T>` (combine) | `BinaryOperator<T>` |
| `Func<T,T>` | `UnaryOperator<T>` |
| `x => x + 1` | `x -> x + 1` |
| `(a, b) => { ... }` | `(a, b) -> { ... }` |
| `MyMethod` (method group) | `this::myMethod` / `Type::staticMethod` |
| `new Foo` (ctor as delegate) | `Foo::new` |
| `d?.Invoke(x)` | call through `Optional`/null-check; `f.apply(x)` |
| `event EventHandler X;` | *(none)* — listener list / library |
| `Expression<Func<T,bool>>` | *(none)* — no expression trees |

---

## ✅ Same as C#

- Lambdas are closures that capture surrounding variables.
- You can assign a lambda to a variable, pass it to a method, and return it.
- Method references (`Type::method`) are Java's "method group conversion."
- Higher-order functions, currying-by-hand, and composition (`andThen`, `compose`) all work.

---

## 🔀 Key differences

### 1. There is no `delegate` type — lambdas need a *functional interface*

In C#, a lambda's type is a delegate. In Java, a lambda's *target type* is any interface
with a single abstract method (a **SAM type**, a.k.a. functional interface).

```csharp
// C#
Func<int, int> square = x => x * x;
Action<string> log = s => Console.WriteLine(s);
```

```java
// Java
Function<Integer, Integer> square = x -> x * x;   // note: boxed Integer (no Func<int,int>)
Consumer<String> log = s -> System.out.println(s);
```

The JDK ships the common shapes in `java.util.function`. To avoid boxing for primitives,
there are specialized variants: `IntFunction<R>`, `ToIntFunction<T>`, `IntUnaryOperator`,
`IntPredicate`, `IntConsumer`, `IntSupplier`, and `long`/`double` equivalents.

```java
IntUnaryOperator squareInt = x -> x * x;   // no boxing, unlike Function<Integer,Integer>
int r = squareInt.applyAsInt(5);
```

Define your own when no built-in fits:

```java
@FunctionalInterface
interface Transformer<T> {
    T transform(T input);            // exactly ONE abstract method
    default T transformTwice(T x) { return transform(transform(x)); }  // defaults are fine
}
```

`@FunctionalInterface` is optional but recommended — it makes the compiler enforce the
single-abstract-method rule (like a guard rail; it's not required to *use* a lambda).

### 2. The invocation method name varies

C# delegates are all invoked the same way (`d(x)` or `d.Invoke(x)`). Java's functional
interfaces each name their method differently, so you must remember which one:

```java
Function<T,R>   -> r = f.apply(t);
Supplier<R>     -> r = s.get();
Consumer<T>     -> c.accept(t);
Predicate<T>    -> boolean b = p.test(t);
Runnable        -> r.run();
BiFunction<A,B,R> -> r = f.apply(a, b);
Callable<R>     -> r = c.call();    // like Supplier but may throw checked exceptions
```

### 3. Method references — four flavors

```java
// 1. Static method            Type::staticMethod
Function<String,Integer> parse = Integer::parseInt;

// 2. Instance method of a particular object
Consumer<String> print = System.out::println;

// 3. Instance method of an arbitrary object of a type   (first arg becomes the receiver)
Function<String,Integer> len = String::length;   // s -> s.length()

// 4. Constructor reference
Supplier<ArrayList<String>> make = ArrayList::new;
Function<Integer, int[]> arr = int[]::new;       // size -> new int[size]
```

### 4. No events — roll your own listeners

C# bakes the observer pattern into the language:

```csharp
// C#
public event EventHandler<PriceChange> PriceChanged;
PriceChanged += OnPriceChanged;          // subscribe
PriceChanged?.Invoke(this, new(...));    // raise
```

Java has none of this syntax. The idiomatic equivalent is a list of listener callbacks
that you manage manually:

```java
// Java
public interface PriceListener { void onChange(PriceChange e); }

private final List<PriceListener> listeners = new CopyOnWriteArrayList<>();
public void addPriceListener(PriceListener l)    { listeners.add(l); }
public void removePriceListener(PriceListener l) { listeners.remove(l); }

private void firePriceChanged(PriceChange e) {
    for (PriceListener l : listeners) l.onChange(e);   // you do the null/empty handling
}
```

`CopyOnWriteArrayList` is the common choice so firing while another thread subscribes
doesn't throw. For richer scenarios people use `java.beans.PropertyChangeSupport`, Spring's
`ApplicationEventPublisher`, or a reactive library (Project Reactor / RxJava).

### 5. Captured locals must be *effectively final*

```csharp
// C# — perfectly legal; the closure captures the variable, and you can mutate it
int count = 0;
Action inc = () => count++;
inc(); inc();   // count == 2
```

```java
// Java — COMPILE ERROR: count must be effectively final
int count = 0;
Runnable inc = () -> count++;   // ❌ "Variable used in lambda should be final or effectively final"
```

Java captures the *value*, not the variable, so it forbids mutation. Work around it with a
mutable holder (an array, an `AtomicInteger`, or a field):

```java
AtomicInteger count = new AtomicInteger();
Runnable inc = count::incrementAndGet;   // OK — the reference is final, the object mutates
```

### 6. No expression trees

C# can compile a lambda into a *data structure* describing the code
(`Expression<Func<T,bool>>`), which is how EF Core translates `Where(x => x.Age > 18)` into
SQL. Java lambdas are **always** compiled to executable behavior — there is no built-in way
to inspect a lambda as an AST. Consequently:

- There is no `IQueryable`. Spring Data JPA translates queries from **method names**
  (`findByAgeGreaterThan`) or `@Query` strings, not from lambdas. (See [07-Streams](07-Streams.md).)
- Libraries that need "code as data" use bytecode tricks (e.g. QueryDSL, jOOQ) instead.

### 7. Composition helpers

```java
Function<Integer,Integer> f = x -> x + 1;
Function<Integer,Integer> g = x -> x * 2;
f.andThen(g).apply(3);   // g(f(3)) = 8
f.compose(g).apply(3);   // f(g(3)) = 7

Predicate<String> nonEmpty = s -> !s.isEmpty();
Predicate<String> shortStr = s -> s.length() < 5;
nonEmpty.and(shortStr).test("hi");      // true
nonEmpty.or(shortStr).negate();
```

---

## 🪤 Traps for C# developers

- **`=>` vs `->`** — pure muscle-memory; the Java compiler error is unhelpful.
- **Can't mutate captured locals** — wrap state in `AtomicInteger`/array/field.
- **No `Func<int,int>`** — `Function<Integer,Integer>` boxes; reach for `IntUnaryOperator` in hot paths.
- **Different invocation method per interface** (`apply`/`get`/`accept`/`test`/`run`) — there's no universal `Invoke`.
- **No multicast delegates** — you can't `+=` two lambdas into one. Compose explicitly (`c1.andThen(c2)` for `Consumer`).
- **No `event`** — don't look for it; build a listener list (`CopyOnWriteArrayList`) or use Spring events.
- **Checked exceptions break the built-in interfaces** — a lambda passed to `Function` can't throw a checked exception. Use `Callable`, wrap in an unchecked exception, or write a custom throwing interface. (See [02-Fundamentals](02-Fundamentals.md) on checked exceptions.)
- **A lambda is not always a new object** — the JVM may cache stateless lambdas, so don't rely on reference identity to add/remove listeners (keep the reference you registered).

---

## 🎯 Idiom shift

- Reach for `java.util.function` first; define `@FunctionalInterface` only when nothing fits.
- Prefer **method references** over lambdas when they read clearly (`stream.map(String::trim)`).
- Replace "event + handler" thinking with "register a listener / publish an event."
- For primitives in hot loops, use the `Int`/`Long`/`Double` specialized functional interfaces to dodge boxing.
- When you need checked-exception-friendly callbacks, prefer `Callable` or a small custom interface over fighting `Function`.

→ Next: [07-Streams.md](07-Streams.md)
