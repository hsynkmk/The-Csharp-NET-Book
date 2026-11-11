# 03 — Object-Oriented Programming

> Maps to C# [02-OOP](../02-OOP/README.md). Classes, members, access, inheritance, polymorphism, interfaces.

---

## ⚡ TL;DR

1. **No properties.** Java has fields + `getXxx()`/`setXxx()` methods by convention (or Lombok/records to generate them).
2. **Methods are virtual by default;** use `final` to prevent overriding (the opposite of C#'s `virtual`/`sealed` opt-in).
3. **Default access is package-private**, not `private` — a member with no modifier is visible to the whole package.
4. **`extends` for classes, `implements` for interfaces** — two keywords, and you can `extends` only one class.
5. **`@Override` is an annotation, not a keyword**, and it's optional (but always use it).

---

## C# → Java mapping

| C# | Java |
|---|---|
| `class C : Base, IFoo` | `class C extends Base implements Foo` |
| `public int X { get; set; }` | `private int x;` + `getX()`/`setX()` (or Lombok `@Data`) |
| `public int X { get; }` | `final` field + `getX()` |
| `virtual` / `override` | (virtual by default) / `@Override` |
| `sealed class` (no inherit) | `final class` |
| `sealed override` (no further override) | `final` method |
| `abstract` | `abstract` |
| `static` member | `static` member |
| `internal` | (no exact match — closest is package-private) |
| `protected internal` | `protected` (≈, but Java `protected` also = package) |
| `this(...)` ctor chaining | `this(...)` |
| `: base(...)` | `super(...)` |
| `base.Method()` | `super.method()` |
| `new` (method hiding) | (no keyword; hiding happens but is discouraged) |
| `partial class` | *(none)* |
| primary constructor `class C(int x)` | record, or normal ctor (no primary ctors for classes) |

---

## ✅ Same as C#

- Single inheritance of classes; multiple interface implementation.
- `abstract` classes and methods; constructors; `this`; static members; nested types.
- Polymorphism through virtual dispatch; upcasting/downcasting; `instanceof` (≈ `is`).
- Constructors run base-first; field initializers run in declaration order.
- `protected` exists; `static` initialization blocks ≈ static constructors.

---

## 🔀 Key differences

### 1. No properties — getters and setters

Java has no property syntax. The convention is private fields + accessor methods:

```java
// Java
public class Person {
    private String name;            // field
    private int age;

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public int getAge() { return age; }
    public void setAge(int age) { this.age = age; }
    public boolean isActive() { return active; }   // boolean getters use 'is'
}
```

```csharp
// C#
public class Person {
    public string Name { get; set; }
    public int Age { get; set; }
    public bool IsActive { get; set; }
}
```

Because this is so verbose, real Java code uses one of:
- **`record`** for immutable data (Java 16+): `record Person(String name, int age) {}` — generates accessors named `name()`/`age()` (no `get` prefix!), `equals`, `hashCode`, `toString`, and a canonical constructor. This is the closest to a C# record / positional `init` properties.
- **Lombok**: annotate the class with `@Getter @Setter` / `@Data` and it generates accessors at compile time. Extremely common in enterprise codebases. (See [18-BestPractices](18-BestPractices.md).)

There is no `{ get; set; }`, no `init`, no expression-bodied members, no auto-implemented property backing fields.

### 2. Access modifiers — default is package-private

| Modifier | Visible to | C# analogue |
|---|---|---|
| `public` | everyone | `public` |
| `protected` | subclasses **+ same package** | `protected internal`-ish |
| *(none)* | **same package only** (package-private / "default") | `internal`-ish (but scoped to package, not assembly) |
| `private` | the class only | `private` |

Key surprises:
- **No modifier ≠ private.** Omitting the modifier gives *package-private* access — the member is visible to every class in the same package. C# developers expect `private`; Java gives package-wide visibility.
- There is **no `internal`**. Java's visibility boundary is the *package*, not the assembly/JAR. `public` means visible to everyone who has the JAR.
- `protected` in Java *also* grants package access, which is broader than C#'s `protected`.

### 3. Virtual by default; `final` to lock down

```java
public class Base {
    public void hello() { ... }          // virtual by default — subclasses can override
    public final void locked() { ... }   // final == cannot be overridden (like C# sealed/non-virtual)
}

public class Derived extends Base {
    @Override                            // annotation, optional but use it
    public void hello() { ... }
}
```

```csharp
// C# — opt IN to virtual
public class Base {
    public virtual void Hello() { }
    public void Locked() { }   // non-virtual by default
}
public class Derived : Base {
    public override void Hello() { }
}
```

This is inverted from C#. In C# you opt *into* polymorphism with `virtual`; in Java everything is overridable unless you mark it `final`. `@Override` doesn't enable overriding (it always works) — it just asks the compiler to verify you actually are overriding something.

**Method hiding:** C#'s `new` keyword has no Java equivalent. If a subclass declares a method with the same signature on a `static` method, it *hides*; for instance methods it *overrides*. Java has no `new`-modifier ceremony — just don't hide methods.

### 4. Inheritance & constructors

```java
public class Animal {
    private final String name;
    public Animal(String name) { this.name = name; }
}

public class Dog extends Animal {
    public Dog(String name) {
        super(name);          // C#: : base(name)
    }
}
```

- `super(...)` calls the base constructor; `super.method()` calls the base method.
- `this(...)` chains to another constructor in the same class.
- If you don't call `super(...)`, the compiler inserts a call to the no-arg base constructor — and errors if none exists.

### 5. Interfaces with `default` and `static` methods

```java
public interface Repository<T> {
    Optional<T> findById(long id);

    default boolean exists(long id) {       // default method — has a body (Java 8+)
        return findById(id).isPresent();
    }

    static Repository<?> empty() { ... }    // static interface method
}
```

C# 8 added default interface methods; Java 8 had them first. Same idea: provide a body so implementers inherit behavior. Interfaces can also have `static` and (Java 9+) `private` helper methods, but **no instance fields** (only `public static final` constants).

### 6. Sealed hierarchies (Java 17+)

Java's `sealed` means something different from C#'s `sealed`:

```java
// Java sealed == restricted inheritance (matches C# 'sealed' hierarchy of records, not C# 'sealed class')
public sealed interface Shape permits Circle, Square, Triangle {}
public record Circle(double r) implements Shape {}
public record Square(double s) implements Shape {}
public final class Triangle implements Shape {}   // permitted subtypes must be final/sealed/non-sealed
```

- C# `sealed class` (cannot be inherited) == Java **`final class`**.
- Java `sealed ... permits` == an exhaustively-known set of subtypes — pairs beautifully with pattern-matching `switch` (no `default` needed). The C# equivalent is **C# 15's `closed` modifier** (subtypes restricted to the same assembly rather than an explicit `permits` list) — see [11-AdvancedLanguage](11-AdvancedLanguage.md) and [C# 15](../11-ModernFeatures/09-CSharp15.md#closed-hierarchies).

---

## 🪤 Traps for C# developers

- **A member with no access modifier is package-private, not private.** Easy to leak API accidentally.
- **Everything is overridable by default** — if you're designing a library, mark classes/methods `final` deliberately (Effective Java: "design for inheritance or prohibit it").
- **Record accessors have no `get` prefix:** `person.name()`, not `person.getName()` or `person.Name`.
- **No `internal`** — you cannot hide a `public` type from other JARs the way C# hides from other assemblies. Use package-private + careful packaging, or JPMS.
- **Calling an overridable method from a constructor** runs the subclass override before the subclass is initialized — a classic Java bug (same hazard as C#, but more likely here since everything is virtual).
- **`this.field = field`** is everywhere because constructor params usually shadow fields.

---

## 🎯 Idiom shift

- Prefer **constructor injection + `final` fields** for immutability (Spring encourages this too).
- Use **records** for DTOs/value objects; **Lombok** for mutable entities if your team uses it.
- Always annotate overrides with `@Override`.
- Default to `final` classes for value types and utilities; design explicitly for inheritance only when needed.

→ Next: [04-TypeSystem.md](04-TypeSystem.md)
