# Spring 06 — Observability, Messaging & Background Work

> Maps to [Observability-Messaging-Background](../../37-Study/20-Observability-Messaging-Background.md). **Actuator + Micrometer** replace health checks + OpenTelemetry plumbing, **Spring for Kafka** replaces MassTransit, and **`@Scheduled`/`@Async`** replace hosted/background services.

---

## ⚡ TL;DR

1. **Spring Boot Actuator** exposes health, metrics, info, env, and more over HTTP — built-in production endpoints (≈ health checks + diagnostic middleware, but richer out of the box).
2. **Micrometer** is the metrics facade (≈ OpenTelemetry Metrics / `System.Diagnostics.Metrics`); it ships counters/timers/gauges to Prometheus, OTLP, etc. **Micrometer Tracing** does distributed tracing.
3. **Logging:** SLF4J + Logback with **MDC** for correlation IDs (≈ `ILogger` + logging scopes). Tracing auto-populates trace/span IDs in logs.
4. **Messaging:** **Spring for Apache Kafka** (`@KafkaListener`) and **Spring AMQP** (RabbitMQ, `@RabbitListener`) ≈ MassTransit/NServiceBus consumers. The **transactional outbox** pattern applies identically.
5. **Background work:** `@Scheduled` (cron/fixed-rate, ≈ `IHostedService`/Quartz) and `@Async` (fire-and-forget on a thread pool/virtual threads). For events in-process, `ApplicationEventPublisher` ≈ MediatR notifications.

---

## ASP.NET Core → Spring mapping

| ASP.NET Core / .NET | Spring |
|---|---|
| health checks (`/health`) | Actuator `/actuator/health` |
| `System.Diagnostics.Metrics` / OTel | Micrometer (`MeterRegistry`) |
| OpenTelemetry tracing | Micrometer Tracing (Brave/OTel bridge) |
| `ILogger` + scopes | SLF4J + Logback + MDC |
| `IHostedService` / `BackgroundService` | `@Scheduled` / `ApplicationRunner` |
| `Task.Run` fire-and-forget | `@Async` method (returns `void`/`CompletableFuture`) |
| MediatR notifications | `ApplicationEventPublisher` + `@EventListener` |
| MassTransit / NServiceBus (Kafka) | Spring for Apache Kafka `@KafkaListener` |
| MassTransit (RabbitMQ) | Spring AMQP `@RabbitListener` |
| outbox pattern | outbox pattern (same) |
| Quartz.NET | `@Scheduled` / Quartz (Spring integration) |

---

## ✅ Same as C#

- Health/readiness/liveness probes, metrics, distributed tracing, structured logging.
- Correlation IDs propagated across service hops and into logs.
- Pub/sub and queue-based messaging with consumers, retries, and dead-letter queues.
- Scheduled jobs and background processing decoupled from request handling.
- The outbox pattern to avoid dual-write inconsistency.

---

## 🔀 Key differences

### 1. Actuator — production endpoints for free

```yaml
# application.yml — expose what you need (locked down by default)
management:
  endpoints:
    web:
      exposure:
        include: health, info, metrics, prometheus
  endpoint:
    health:
      show-details: when-authorized
```

Add `spring-boot-starter-actuator` and you get `/actuator/health`, `/actuator/metrics`,
`/actuator/prometheus`, `/actuator/env`, `/actuator/loggers` (change log levels at runtime!),
and more. Custom health indicator:

```java
@Component
public class QueueHealthIndicator implements HealthIndicator {
    public Health health() {
        return queueReachable() ? Health.up().build()
                                : Health.down().withDetail("queue", "unreachable").build();
    }
}
```

### 2. Micrometer metrics

```java
@Service
public class OrderMetrics {
    private final Counter placed;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {           // inject the registry
        this.placed = registry.counter("orders.placed");
        this.processing = registry.timer("orders.processing");
    }

    public void recordPlaced() { placed.increment(); }
    public void timeProcessing(Runnable work) { processing.record(work); }
}
```

`MeterRegistry` ≈ `IMeterFactory`/`Meter`. Add `micrometer-registry-prometheus` and metrics
appear at `/actuator/prometheus`. Counters/gauges/timers/distribution summaries map directly
to OTel/`System.Diagnostics.Metrics` instruments.

### 3. Tracing + correlated logs

```yaml
# add micrometer-tracing-bridge-otel + an exporter (e.g. OTLP/Zipkin)
management:
  tracing:
    sampling:
      probability: 1.0     # sample everything in dev
```

With tracing on, Spring auto-creates spans for HTTP/DB/messaging and injects `traceId`/`spanId`
into the **MDC**, so your Logback pattern can print them:

```java
private static final Logger log = LoggerFactory.getLogger(OrderService.class);
// add your own context to the MDC (like a logging scope)
try (var ignored = MDC.putCloseable("orderId", id.toString())) {
    log.info("processing order");     // log line carries orderId + traceId + spanId
}
```

MDC ≈ `ILogger.BeginScope`; tracing context propagation across services is automatic for
supported clients (`RestClient`/`WebClient`/Kafka).

### 4. Scheduled jobs

```java
@EnableScheduling
@Configuration
class SchedulingConfig {}

@Component
public class ReportJob {
    @Scheduled(cron = "0 0 2 * * *")                 // 02:00 daily
    public void nightly() { generateReport(); }

    @Scheduled(fixedRate = 30_000)                   // every 30s
    public void poll() { checkQueue(); }
}
```

`@Scheduled` ≈ a `BackgroundService` with a timer / Quartz. For one-shot startup work, use
`ApplicationRunner`/`CommandLineRunner` (see [01-DI-IoC](01-DI-IoC.md)). Long-running daemons
are a `@Component` that starts a virtual-thread loop in `@PostConstruct`.

### 5. Async fire-and-forget

```java
@EnableAsync
@Configuration
class AsyncConfig {}

@Service
public class EmailService {
    @Async
    public void sendWelcome(String to) { /* runs on a separate thread, caller returns immediately */ }

    @Async
    public CompletableFuture<Report> build() { return CompletableFuture.completedFuture(...); }
}
```

`@Async` ≈ `Task.Run` fire-and-forget. Configure it to use virtual threads
(`spring.threads.virtual.enabled=true`) so unbounded async work doesn't exhaust a fixed pool
(see [../09-Concurrency.md](../09-Concurrency.md)). Same self-invocation proxy caveat applies.

### 6. Messaging (Kafka) + outbox

```java
@Component
public class OrderConsumer {
    @KafkaListener(topics = "orders", groupId = "fulfillment")
    public void onOrder(OrderEvent event) {                 // ≈ a MassTransit consumer
        fulfillmentService.handle(event);
    }
}

// publish
@Service
class OrderPublisher {
    private final KafkaTemplate<String, OrderEvent> kafka;
    OrderPublisher(KafkaTemplate<String, OrderEvent> kafka) { this.kafka = kafka; }
    void publish(OrderEvent e) { kafka.send("orders", e.id(), e); }
}
```

In-process events (the MediatR analog) use Spring's event bus:

```java
publisher.publishEvent(new OrderPlaced(id));     // ApplicationEventPublisher

@EventListener
@Async                                            // optional: handle off the publishing thread
void on(OrderPlaced e) { ... }
```

The **transactional outbox** (write event to an outbox table in the same DB transaction, relay
to Kafka separately) is the same pattern you'd use in .NET to avoid dual-write inconsistency —
combine `@Transactional` (see [03-SpringData-JPA](03-SpringData-JPA.md)) with a relay poller.

---

## 🪤 Traps for C# developers

- **Actuator endpoints are restricted by default** — only `/health` is exposed; you must opt-in to others and secure them (they leak env/config).
- **Annotations need their `@Enable*`** — `@Scheduled` needs `@EnableScheduling`, `@Async` needs `@EnableAsync`, or they silently no-op.
- **`@Async`/`@Scheduled` self-invocation** bypasses the proxy (no async/schedule) — same trap as `@Transactional`/`@Cacheable`.
- **`@Async` swallows exceptions** on `void` methods — provide an `AsyncUncaughtExceptionHandler` or return `CompletableFuture` to observe failures.
- **Default `@Async`/`@Scheduled` pools are tiny** — a single-thread scheduler serializes jobs; configure a pool or virtual threads.
- **MDC doesn't propagate across threads automatically** — `@Async`/manual threads lose MDC unless you use task decorators (Micrometer context propagation handles this for tracing).
- **`@KafkaListener` offset/ack semantics** — auto-commit can lose/double-process messages on failure; understand ack modes and DLQ config (same care as MassTransit).
- **Don't fire-and-forget without a strategy** — unobserved `@Async` failures vanish; add logging/retry.

---

## 🎯 Idiom shift

- Add **Actuator** for health/metrics; expose and secure endpoints deliberately.
- Instrument with **Micrometer** (`MeterRegistry`) and enable **Micrometer Tracing**; let it populate `traceId`/`spanId` into logs via **MDC**.
- Schedule with **`@Scheduled`** (+ `@EnableScheduling`); do fire-and-forget with **`@Async`** on virtual threads.
- Consume messages with **`@KafkaListener`/`@RabbitListener`**; use **`ApplicationEventPublisher`** for in-process events (the MediatR role).
- Apply the **outbox pattern** for reliable publish-with-persistence.

→ Next: [07-Config-Deployment.md](07-Config-Deployment.md)
