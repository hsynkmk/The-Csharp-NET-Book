# 13 — Reflection & Annotations

> Maps to C# [13-Reflection](../13-Reflection/README.md). Attributes become **annotations**, and source generators become **annotation processors (APT)**.

---

## ⚡ TL;DR

1. **Attributes → annotations.** `[Serializable]` becomes `@Serializable`-style `@interface` types. The whole Spring ecosystem is annotation-driven (`@Component`, `@Autowired`, ...).
2. **Retention matters.** Java annotations can be discarded at compile time, kept in the class file, or kept at **runtime** (`@Retention(RUNTIME)`) — only runtime-retained ones are visible to reflection. C# attributes are always in metadata.
3. **Reflection API:** `Class<?>`, `Field`, `Method`, `Constructor` ≈ `Type`, `FieldInfo`, `MethodInfo`. `obj.getClass()` ≈ `obj.GetType()`; `Foo.class` ≈ `typeof(Foo)`.
4. **Type erasure limits reflection** — you can't recover a generic's runtime type args from an instance (see [05-Generics](05-Generics.md)).
5. **Source generators → annotation processors (APT)** run at compile time; **runtime** code-gen uses bytecode libraries (ByteBuddy/CGLIB) — which is how Spring proxies work.

---

## C# → Java mapping

| C# | Java |
|---|---|
| `[MyAttribute]` | `@MyAnnotation` |
| `class MyAttribute : Attribute` | `@interface MyAnnotation {}` |
| `[AttributeUsage(...)]` | `@Target(...)` + `@Retention(...)` |
| `typeof(Foo)` | `Foo.class` |
| `obj.GetType()` | `obj.getClass()` |
| `Type` | `Class<?>` |
| `FieldInfo` / `PropertyInfo` | `Field` (no properties) |
| `MethodInfo` | `Method` |
| `ConstructorInfo` | `Constructor<?>` |
| `Activator.CreateInstance(t)` | `clazz.getDeclaredConstructor().newInstance()` |
| `GetCustomAttribute<T>()` | `element.getAnnotation(T.class)` |
| `MethodInfo.Invoke` | `method.invoke(target, args)` |
| `Assembly` | `Module` / `ClassLoader` / `Package` |
| `dynamic` | *(none)* |
| Source Generators (Roslyn) | Annotation Processors (`javax.annotation.processing`, APT) |
| `Expression`/`Reflection.Emit` | ByteBuddy / CGLIB / ASM (bytecode generation) |

---

## ✅ Same as C#

- Inspect types, fields, methods, constructors at runtime; instantiate and invoke reflectively.
- Read custom metadata (attributes/annotations) to drive frameworks (DI, serialization, validation).
- Reflection is slower than direct calls and the basis of most framework "magic."
- `setAccessible(true)` ≈ binding flags to reach non-public members (now restricted by the module system).

---

## 🔀 Key differences

### 1. Defining and using annotations

```csharp
// C#
[AttributeUsage(AttributeTargets.Method)]
public class RetryAttribute : Attribute { public int Times { get; set; } }

[Retry(Times = 3)]
public void DoWork() { }
```

```java
// Java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)        // REQUIRED to read it via reflection
public @interface Retry {
    int times() default 1;                 // members are methods with optional defaults
}

@Retry(times = 3)
public void doWork() { }
```

Annotation members are declared like abstract methods and can default. Single-member
annotations conventionally name the member `value()` so you can write `@Retry(3)`.

### 2. Retention policies — the big conceptual difference

C# attributes always live in metadata. Java lets you choose:

| `@Retention` | Visible to | Example |
|---|---|---|
| `SOURCE` | compiler only (discarded) | `@Override`, `@SuppressWarnings`, Lombok |
| `CLASS` (default) | in `.class`, not at runtime | bytecode tools |
| `RUNTIME` | reflection | Spring/JPA/Jackson annotations |

If a framework reads an annotation reflectively (Spring, Jackson, Bean Validation), it
**must** be `@Retention(RUNTIME)`. Forgetting this is a classic "my annotation does nothing" bug.

### 3. Reflection API basics

```java
Class<?> clazz = obj.getClass();             // or Foo.class, or Class.forName("com.x.Foo")

for (Field f : clazz.getDeclaredFields()) {
    f.setAccessible(true);                    // bypass private (subject to module rules)
    Object value = f.get(obj);
}

Method m = clazz.getDeclaredMethod("doWork");
m.invoke(obj);

Object instance = clazz.getDeclaredConstructor(String.class).newInstance("arg");

// read an annotation
Retry r = m.getAnnotation(Retry.class);
if (r != null) System.out.println(r.times());
```

### 4. Erasure cripples generic reflection

```java
List<String> list = new ArrayList<>();
list.getClass();                  // class java.util.ArrayList — no <String> info

// You CANNOT get String back from the instance. You CAN read generic info from
// *declarations* (fields, method signatures) via getGenericType():
Field f = Holder.class.getDeclaredField("names");   // List<String> names;
ParameterizedType pt = (ParameterizedType) f.getGenericType();
Type arg = pt.getActualTypeArguments()[0];          // class java.lang.String
```

This is why Jackson/Gson need a **`TypeReference`/`TypeToken`** to deserialize generics:
`new TypeReference<List<User>>(){}` captures the type via an anonymous subclass. (See
[14-IO-Serialization](14-IO-Serialization.md).)

### 5. Compile-time codegen: annotation processors (APT) vs source generators

```java
// An annotation processor runs during javac and can emit new source files
@SupportedAnnotationTypes("com.x.Builder")
@SupportedSourceVersion(SourceVersion.RELEASE_25)
public class BuilderProcessor extends AbstractProcessor {
    @Override public boolean process(Set<? extends TypeElement> annos, RoundEnvironment env) {
        // inspect elements, generate .java with Filer
        return true;
    }
}
```

This is the conceptual twin of Roslyn source generators. Libraries built on APT:
**Lombok** (`@Data`, `@Builder`, `@Slf4j`), **MapStruct** (mappers), **Dagger** (DI),
**immutables**. The Spring Boot annotation processor generates configuration metadata.

### 6. Runtime codegen & proxies — how frameworks do "magic"

There's no `Reflection.Emit`. Runtime bytecode generation uses libraries:

- **JDK dynamic proxies** (`java.lang.reflect.Proxy`) — only for interfaces.
- **CGLIB / ByteBuddy / ASM** — subclass-based proxies for concrete classes.

Spring uses these to implement `@Transactional`, `@Cacheable`, AOP aspects, and lazy beans
by wrapping your object in a generated proxy. (See [Spring/01-DI-IoC](Spring/01-DI-IoC.md).)

---

## 🪤 Traps for C# developers

- **Forgetting `@Retention(RUNTIME)`** — the annotation compiles but is invisible to reflection; the framework silently ignores it.
- **Type erasure** — you can't get `List<String>`'s `String` from an instance; use `TypeReference`/`TypeToken` or reflect over declarations.
- **`setAccessible(true)` can throw under JPMS** — strong encapsulation blocks reflection into modules unless `opens` is declared (`InaccessibleObjectException`).
- **No properties** — reflect over `Field`s and getter/setter `Method`s separately; there's no `PropertyInfo`.
- **Annotation members can't be arbitrary types** — only primitives, `String`, `Class`, enums, annotations, and arrays of those.
- **Reflection is checked-exception-heavy** — `NoSuchMethodException`, `IllegalAccessException`, `InvocationTargetException` all must be handled.
- **Proxies are subtype-based** — a Spring `@Transactional` self-invocation (`this.method()`) bypasses the proxy; same gotcha class as C# DI interceptors.

---

## 🎯 Idiom shift

- Think "**annotation + framework that reads it**" — Spring/JPA/Jackson are configured almost entirely by annotations, not XML or fluent code.
- Always set **`@Retention(RUNTIME)`** on annotations meant to be read at runtime.
- For generic deserialization, reach for **`TypeReference`/`TypeToken`**.
- Prefer **compile-time codegen (Lombok/MapStruct/APT)** over runtime reflection where you can — it's faster and AOT/GraalVM-friendly (see [15-InteropNative](15-InteropNative.md)).

→ Next: [14-IO-Serialization.md](14-IO-Serialization.md)
