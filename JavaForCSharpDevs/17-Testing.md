# 17 — Testing

> Maps to C# [31-Testing](../31-Testing/README.md). xUnit/NUnit become **JUnit 5**, Moq becomes **Mockito**, and FluentAssertions becomes **AssertJ**.

---

## ⚡ TL;DR

1. **JUnit 5 (Jupiter)** is the default test framework — `@Test`, `@BeforeEach`, `@ParameterizedTest`. It's the xUnit/NUnit of Java.
2. **Assertions are method calls,** not attributes/operators: `assertEquals(expected, actual)` — **expected comes first** (opposite of some C# habits). Or use **AssertJ** for fluent `assertThat(x).isEqualTo(y)`.
3. **Mocking = Mockito** (`mock`, `when(...).thenReturn(...)`, `verify`). Closest to Moq, slightly different API.
4. **`@SpringBootTest`** spins up the Spring context for integration tests (like `WebApplicationFactory`), and **Testcontainers** runs real DBs/queues in Docker for tests.
5. **No `[Fact]`/`[Theory]` split** — it's `@Test` and `@ParameterizedTest`. Test classes/methods don't need to be `public` (JUnit 5 relaxed that).

---

## C# → Java mapping

| C# (xUnit / NUnit) | Java (JUnit 5) |
|---|---|
| `[Fact]` / `[Test]` | `@Test` |
| `[Theory]` + `[InlineData]` | `@ParameterizedTest` + `@ValueSource`/`@CsvSource` |
| `[Trait]` / `[Category]` | `@Tag` |
| ctor / `[SetUp]` | `@BeforeEach` |
| `IDisposable.Dispose` / `[TearDown]` | `@AfterEach` |
| `[OneTimeSetUp]` | `@BeforeAll` (static) |
| `[Collection]` / fixtures | `@TestInstance`, extensions |
| `[Skip]`/`[Ignore]` | `@Disabled` |
| `Assert.Equal(e, a)` | `assertEquals(e, a)` |
| `Assert.Throws<T>(...)` | `assertThrows(T.class, () -> ...)` |
| `Assert.True(b)` | `assertTrue(b)` |
| FluentAssertions `x.Should().Be(y)` | AssertJ `assertThat(x).isEqualTo(y)` |
| Moq `new Mock<T>()` | Mockito `mock(T.class)` |
| `m.Setup(x => x.F()).Returns(v)` | `when(m.f()).thenReturn(v)` |
| `m.Verify(x => x.F(), Times.Once)` | `verify(m).f()` |
| `WebApplicationFactory<T>` | `@SpringBootTest` + `MockMvc`/`TestRestTemplate` |
| `dotnet test` | `mvn test` / `gradle test` |

---

## ✅ Same as C#

- Arrange-Act-Assert, fixtures, parameterized tests, tagging/filtering, parallel execution.
- Mocking frameworks for stubbing dependencies and verifying interactions.
- Integration tests that boot the app/DI container and exercise HTTP endpoints.
- Test discovery by the build tool; CI runs `test` and fails on red.

---

## 🔀 Key differences

### 1. A JUnit 5 test

```java
import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.*;

class CalculatorTest {

    Calculator calc;

    @BeforeEach
    void setUp() { calc = new Calculator(); }     // runs before each test (like ctor / [SetUp])

    @Test
    void adds_two_numbers() {
        assertEquals(5, calc.add(2, 3));          // expected FIRST, then actual
    }

    @Test
    void throws_on_divide_by_zero() {
        var ex = assertThrows(ArithmeticException.class, () -> calc.divide(1, 0));
        assertTrue(ex.getMessage().contains("zero"));
    }

    @Test
    @Disabled("flaky — see TICKET-123")
    void not_run_yet() { }
}
```

Note: test classes and methods are package-private by convention (no `public` needed in
JUnit 5), and `@DisplayName("...")` gives human-readable names.

### 2. Parameterized tests (`[Theory]` analog)

```java
@ParameterizedTest
@ValueSource(ints = {2, 4, 6, 8})
void is_even(int n) {
    assertEquals(0, n % 2);
}

@ParameterizedTest
@CsvSource({ "2,3,5", "10,20,30", "-1,1,0" })
void adds(int a, int b, int expected) {
    assertEquals(expected, new Calculator().add(a, b));
}

@ParameterizedTest
@MethodSource("provideCases")           // a static method returning Stream<Arguments>
void from_method(int a, int b) { ... }
```

### 3. AssertJ — the FluentAssertions analog (very common)

Plain JUnit assertions are fine, but most teams add AssertJ for readability:

```java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(result).isEqualTo(5);
assertThat(name).startsWith("Jo").hasSize(4);
assertThat(list).hasSize(3).contains("a", "b").doesNotContain("z");
assertThat(person).extracting("name", "age").containsExactly("Jo", 30);
assertThatThrownBy(() -> calc.divide(1, 0))
        .isInstanceOf(ArithmeticException.class)
        .hasMessageContaining("zero");
```

This reads almost identically to FluentAssertions.

### 4. Mockito — mocking (the Moq analog)

```java
import static org.mockito.Mockito.*;

@Test
void uses_repository() {
    UserRepository repo = mock(UserRepository.class);          // like new Mock<T>()
    when(repo.findById(1L)).thenReturn(Optional.of(new User("Jo")));   // Setup().Returns()

    var service = new UserService(repo);
    assertThat(service.nameOf(1L)).isEqualTo("Jo");

    verify(repo).findById(1L);                                 // Verify(..., Times.Once)
    verify(repo, never()).deleteById(any());
}
```

Annotation style with `@Mock`/`@InjectMocks` (needs `@ExtendWith(MockitoExtension.class)`):

```java
@ExtendWith(MockitoExtension.class)
class UserServiceTest {
    @Mock UserRepository repo;
    @InjectMocks UserService service;       // mocks injected into the ctor

    @Test void works() {
        when(repo.count()).thenReturn(5L);
        assertThat(service.total()).isEqualTo(5L);
    }
}
```

Key differences from Moq: you mock against `repo.findById(1L)` (the real call) rather than a
lambda `x => x.FindById(1)`; argument matchers are `any()`, `eq()`, `argThat()`. You can't
mock `final` classes/methods without the inline mock maker (on by default in recent Mockito),
and you can't mock `static` methods without `mockStatic`.

### 5. Spring integration tests

```java
@SpringBootTest                                  // boots the full application context
@AutoConfigureMockMvc
class UserControllerTest {

    @Autowired MockMvc mvc;                       // in-process HTTP, no real server
    @MockitoBean UserService service;             // replace a bean with a mock (Spring Boot 3.4+)

    @Test
    void returns_user() throws Exception {
        when(service.nameOf(1L)).thenReturn("Jo");
        mvc.perform(get("/users/1"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.name").value("Jo"));
    }
}
```

`@SpringBootTest` ≈ `WebApplicationFactory<T>`; `MockMvc` ≈ the in-memory test server;
`@MockitoBean` replaces a bean in the context with a mock (the old name was `@MockBean`).
Slice tests like `@WebMvcTest` / `@DataJpaTest` boot only part of the context for speed.

### 6. Testcontainers — real dependencies in Docker

```java
@Testcontainers
@SpringBootTest
class RepositoryIT {
    @Container
    static PostgreSQLContainer<?> db = new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", db::getJdbcUrl);
        r.add("spring.datasource.username", db::getUsername);
        r.add("spring.datasource.password", db::getPassword);
    }
    // tests run against a real Postgres in a throwaway container
}
```

Testcontainers (spin up real Postgres/Kafka/Redis in Docker for a test) is hugely popular in
Java and has no single dominant .NET counterpart — it's a key part of the Java testing culture.

---

## 🪤 Traps for C# developers

- **`assertEquals(expected, actual)` — expected is first.** Swapping them produces backwards failure messages (NUnit's `Assert.That` is the opposite order).
- **JUnit 4 vs 5 confusion** — old code uses `org.junit.Test` (JUnit 4); new code uses `org.junit.jupiter.api.Test`. Don't mix the imports.
- **`@BeforeAll`/`@AfterAll` must be `static`** (unless you set `@TestInstance(PER_CLASS)`).
- **Mockito can't stub `void` methods with `when`** — use `doThrow(...).when(mock).voidMethod()`.
- **Mocking what you don't own** — Mockito stubs interfaces/classes you control; don't mock value types/records (just build them).
- **`@SpringBootTest` is slow** — it boots the whole context per test class; prefer slice tests (`@WebMvcTest`, `@DataJpaTest`) and plain unit tests where possible.
- **Forgetting `@ExtendWith(MockitoExtension.class)`** leaves `@Mock` fields null.
- **Testcontainers needs Docker** running on the dev/CI machine — tests fail without it.

---

## 🎯 Idiom shift

- Default stack: **JUnit 5 + AssertJ + Mockito** (+ Spring Test + Testcontainers for integration).
- Write `assertThat(actual).isEqualTo(expected)` (AssertJ) to dodge the argument-order trap and read fluently.
- Use **slice tests** (`@WebMvcTest`/`@DataJpaTest`) over full `@SpringBootTest` when you can.
- Reach for **Testcontainers** instead of in-memory fakes when you need DB/queue fidelity.
- Run with `mvn test` / `gradle test`; let CI gate on it (see [16-BuildTooling](16-BuildTooling.md)).

→ Next: [18-BestPractices.md](18-BestPractices.md)
