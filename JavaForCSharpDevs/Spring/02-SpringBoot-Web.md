# Spring 02 — Spring Boot Web (MVC & WebFlux)

> Maps to [ASP.NET Core](../../37-Study/16-AspNetCore.md). Controllers feel similar; the **middleware pipeline becomes servlet filters + Spring interceptors**, and the ordering model is different.

---

## ⚡ TL;DR

1. **`@RestController` + `@GetMapping`** ≈ `[ApiController]` + attribute routing. JSON in/out is automatic via Jackson (see [../14-IO-Serialization.md](../14-IO-Serialization.md)).
2. **No single middleware pipeline.** Cross-cutting concerns split across **servlet `Filter`s** (low-level, all requests), **`HandlerInterceptor`s** (Spring MVC, around controllers), and **`@ControllerAdvice`** (exception handling).
3. **Two web stacks:** **Spring MVC** (servlet, blocking — pair with virtual threads) and **WebFlux** (reactive, non-blocking, `Mono`/`Flux`). MVC is the default and usually the right choice.
4. **Validation** via `@Valid` + Bean Validation annotations (`@NotNull`, `@Size`) ≈ DataAnnotations/FluentValidation.
5. **Exception handling is centralized** with `@ExceptionHandler` + `@ControllerAdvice` (≈ exception-handling middleware / `ProblemDetails`).

---

## ASP.NET Core → Spring mapping

| ASP.NET Core | Spring MVC |
|---|---|
| `[ApiController]` class | `@RestController` |
| `[Route("api/x")]` | `@RequestMapping("/api/x")` |
| `[HttpGet("{id}")]` | `@GetMapping("/{id}")` |
| `[HttpPost]` | `@PostMapping` |
| `[FromRoute]` / `{id}` | `@PathVariable` |
| `[FromQuery]` | `@RequestParam` |
| `[FromBody]` | `@RequestBody` |
| `[FromHeader]` | `@RequestHeader` |
| `IActionResult` / `Results.Ok()` | `ResponseEntity<T>` |
| `[Authorize]` | `@PreAuthorize` / security config (see [04-Security](04-Security.md)) |
| model validation `[ApiController]` auto-400 | `@Valid` + `@ControllerAdvice` |
| middleware (`app.Use...`) | servlet `Filter` / `HandlerInterceptor` |
| exception middleware / `ProblemDetails` | `@ControllerAdvice` + `@ExceptionHandler` |
| `IActionFilter` | `HandlerInterceptor` |
| Minimal API `MapGet` | functional routing (WebFlux) or `@GetMapping` |
| CORS middleware | `@CrossOrigin` / `CorsConfiguration` |

---

## ✅ Same as C#

- Attribute/annotation-based routing, model binding from route/query/body/header.
- Content negotiation and automatic JSON serialization.
- Centralized exception handling producing structured error responses.
- DI into controllers via constructor (see [01-DI-IoC](01-DI-IoC.md)).
- Filters/interceptors for cross-cutting concerns (auth, logging, timing).

---

## 🔀 Key differences

### 1. A controller

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    public OrderController(OrderService service) { this.service = service; }

    @GetMapping("/{id}")
    public ResponseEntity<OrderDto> get(@PathVariable long id) {
        return service.find(id)
                .map(ResponseEntity::ok)                       // Optional -> 200 or 404
                .orElse(ResponseEntity.notFound().build());
    }

    @GetMapping
    public List<OrderDto> list(@RequestParam(defaultValue = "0") int page) {
        return service.list(page);                             // serialized to JSON array
    }

    @PostMapping
    public ResponseEntity<OrderDto> create(@Valid @RequestBody CreateOrder cmd) {
        OrderDto created = service.create(cmd);
        return ResponseEntity.created(URI.create("/api/orders/" + created.id())).body(created);
    }
}
```

```csharp
// ASP.NET Core equivalent
[ApiController, Route("api/orders")]
public class OrderController(OrderService service) : ControllerBase {
    [HttpGet("{id}")]
    public ActionResult<OrderDto> Get(long id) =>
        service.Find(id) is { } o ? Ok(o) : NotFound();
}
```

`ResponseEntity<T>` is `IActionResult`/`ActionResult<T>`; return a plain object/`List` and
Spring wraps it as `200 OK` with JSON.

### 2. The pipeline: filters vs interceptors vs advice

ASP.NET Core has one ordered middleware pipeline. Spring splits responsibilities:

```java
// 1. Servlet Filter — lowest level, sees EVERY request (static resources too), like early middleware
@Component
public class RequestLoggingFilter extends OncePerRequestFilter {
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        long start = System.nanoTime();
        chain.doFilter(req, res);                       // call the rest of the chain
        log.info("{} {} took {}ms", req.getMethod(), req.getRequestURI(),
                 (System.nanoTime() - start) / 1_000_000);
    }
}

// 2. HandlerInterceptor — Spring MVC level, around matched controllers (like an action filter)
@Component
public class AuthInterceptor implements HandlerInterceptor {
    public boolean preHandle(HttpServletRequest req, HttpServletResponse res, Object handler) {
        return true;   // return false to short-circuit
    }
}
```

Order is controlled with `@Order`/`FilterRegistrationBean` (filters) and registration order
(interceptors) — not a single linear `app.Use(...)` sequence. Security is itself a filter
chain (see [04-Security](04-Security.md)).

### 3. Validation

```java
public record CreateOrder(
    @NotBlank String customerId,
    @Min(1) int quantity,
    @Email String contactEmail
) {}

@PostMapping
public OrderDto create(@Valid @RequestBody CreateOrder cmd) { ... }   // 400 on violation
```

Add `spring-boot-starter-validation`. `@Valid` triggers Bean Validation; violations throw
`MethodArgumentNotValidException`, which you translate centrally (below). This is the
`[ApiController]` auto-400 / FluentValidation analog.

### 4. Centralized exception handling

```java
@RestControllerAdvice                                   // applies to all controllers
public class ApiExceptionHandler {

    @ExceptionHandler(EntityNotFoundException.class)
    public ProblemDetail notFound(EntityNotFoundException ex) {
        return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, ex.getMessage());
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ProblemDetail invalid(MethodArgumentNotValidException ex) {
        var pd = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        pd.setDetail(ex.getBindingResult().getAllErrors().toString());
        return pd;
    }
}
```

`@ControllerAdvice`/`@RestControllerAdvice` ≈ exception-handling middleware; Spring supports
RFC 9457 `ProblemDetail` natively (≈ `ProblemDetails`).

### 5. MVC vs WebFlux (blocking vs reactive)

```java
// Spring MVC — blocking, returns a value (run on virtual threads for scalability)
@GetMapping("/{id}") public User get(@PathVariable long id) { return service.find(id); }

// WebFlux — reactive, returns a publisher (non-blocking, backpressure)
@GetMapping("/{id}") public Mono<User> get(@PathVariable long id) { return service.findReactive(id); }
@GetMapping        public Flux<User> all()                       { return service.streamAll(); }
```

`Mono<T>` ≈ `Task<T>` (0..1), `Flux<T>` ≈ `IAsyncEnumerable<T>` (0..N). **Prefer MVC + virtual
threads** (`spring.threads.virtual.enabled=true`) for most apps — it gives async-like
scalability with simple blocking code (see [../09-Concurrency.md](../09-Concurrency.md)).
Choose WebFlux only when you need streaming/backpressure or a fully non-blocking stack.

---

## 🪤 Traps for C# developers

- **There's no single middleware pipeline** — split logic across filters/interceptors/advice and set order explicitly.
- **`@RestController` vs `@Controller`** — `@Controller` returns view names (server-rendered); `@RestController` = `@Controller` + `@ResponseBody` (JSON). Using the wrong one returns the string as a view name.
- **`@RequestParam` is required by default** — set `required=false` or a `defaultValue`, else missing params 400.
- **Validation needs `@Valid`** — annotations alone do nothing without it on the parameter.
- **WebFlux is all-or-nothing** — blocking inside a reactive chain stalls the event loop; don't mix `Thread.sleep`/JDBC into `Mono`/`Flux` without `subscribeOn(boundedElastic)`.
- **Jackson needs getters or records** — a class with private fields and no accessors serializes as `{}` (see [../14-IO-Serialization.md](../14-IO-Serialization.md)).
- **Filters see requests interceptors don't** (and vice versa) — pick the right layer for your concern.
- **No `[FromServices]` needed** — controller dependencies are injected via the constructor, not per-action parameters.

---

## 🎯 Idiom shift

- Build endpoints with **`@RestController` + `@GetMapping`/`@PostMapping`**, return objects/`ResponseEntity`.
- Centralize errors in **`@RestControllerAdvice`** returning `ProblemDetail`.
- Put cross-cutting logic in the **right layer**: `Filter` (everything) vs `HandlerInterceptor` (controllers) vs advice (exceptions).
- Default to **Spring MVC + virtual threads**; reach for WebFlux only for streaming/backpressure.
- Validate DTOs with **`@Valid` + Bean Validation** annotations.

→ Next: [03-SpringData-JPA.md](03-SpringData-JPA.md)
