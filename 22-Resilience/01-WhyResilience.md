# Why Resilience

## What it is

Distributed systems fail constantly in small ways: a network packet drops, a service is briefly overloaded, a database has a transient deadlock, a dependency is mid-deploy, a connection times out. **Resilience** is the discipline of designing systems that **keep working acceptably despite these failures** — recovering from transient faults, isolating failing components, and degrading gracefully rather than collapsing.

```
Without resilience: a 200ms blip in service B → requests to A pile up waiting → A's threads exhaust →
                    A starts failing too → the failure cascades across the system.

With resilience:    B blips → A retries transient failures, the circuit breaker trips if B is truly down,
                    timeouts free A's threads, a fallback degrades gracefully → A stays up.
```

In a microservices/cloud world, **failure is the normal case, not the exception** — a service with 50 dependencies, each 99.9% available, is itself far less than 99.9% available unless it handles dependency failures. Resilience is what makes a system robust at scale.

## Why it exists

In a distributed system **something is always failing somewhere**: a pod restarting, a network blip, a throttled database, a slow third-party API. Code written as if calls always succeed turns those routine partial failures into user-visible outages and cascading collapse. Resilience engineering accepts failure as normal, and designs each call and each service to **degrade gracefully** instead.

---

## Resilience vs reliability

These related terms mean different things:

- **Reliability** — the system *doesn't fail* (high availability, correctness). Achieved through redundancy, testing, good code, robust infrastructure.
- **Resilience** — the system *recovers from / tolerates failure* gracefully. Achieved through retry, circuit breakers, timeouts, fallbacks, bulkheads.

You can't make dependencies perfectly reliable (networks and remote services *will* fail), so you build **resilience** to handle their failures. Reliability reduces how often things break; resilience controls what happens *when* they break. A robust system needs both — but resilience is specifically about graceful behavior under failure.

---

## What can fail (the failure taxonomy)

Resilience strategies target different failure modes:

| Failure | Example | Strategy |
|---|---|---|
| **Transient** | a momentary network blip, transient DB deadlock | **retry** (with backoff) |
| **Sustained** | a dependency is down/overloaded for minutes | **circuit breaker** (fail fast, let it recover) |
| **Slow** | a dependency responds but very slowly | **timeout** (don't wait forever) |
| **Overload** | too many concurrent calls to one resource | **bulkhead** (bound concurrency) |
| **Total** | a non-critical dependency is unavailable | **fallback** (degrade gracefully) |
| **Tail latency** | most calls fast, some very slow | **hedging** (race a second call) |

The art is matching the strategy to the failure: retry helps a transient blip but *worsens* a sustained outage (more load on a struggling service) — that's what the circuit breaker is for. The rest of this chapter covers each strategy ([02-Polly.md](02-Polly.md) onward).

---

## The cascading failure problem

The reason resilience matters so much: failures **cascade**. A single slow/failing dependency can take down a whole system if unhandled:

```
Service B slows down (e.g., 5s instead of 50ms)
  → Service A's calls to B block, holding A's threads/connections
  → A's thread pool / connection pool exhausts ([Ch01 §08])
  → A can't serve ANY requests (even those not needing B) → A appears down
  → Services calling A now block and exhaust → the failure spreads upstream
  → the whole system is down because of one slow dependency
```

This is **cascading failure**, and it's why a single weak link can collapse a distributed system. Resilience patterns break the cascade:
- **Timeouts** stop A's threads from blocking forever on slow B.
- **Circuit breakers** make A fail fast (not wait) once B is clearly down.
- **Bulkheads** isolate B-related calls so they can't exhaust *all* of A's resources.
- **Fallbacks** let A keep serving (degraded) when B is unavailable.

Together they contain a failure to its blast radius instead of letting it spread.

---

## Resilience is a system property, not a library

While this chapter focuses on tools (Polly, the resilience pipeline — [02](02-Polly.md)/[03](03-ResiliencePipeline.md)), resilience is ultimately a **design property**:
- **Bound everything** — every outbound call has a timeout; every queue/pool has a limit. Unbounded waits and resources are how cascades happen.
- **Isolate failures** — bulkheads, separate pools, circuit breakers per dependency, so one failure doesn't sink everything.
- **Degrade gracefully** — decide per dependency what happens when it's down (fallback, cached data, partial response, or fail — a payment can't fall back, a recommendations widget can).
- **Design for at-least-once / idempotency** — retries and redeliveries mean operations run more than once ([Ch24 §07](../24-Messaging/07-Patterns.md), [Ch25 §08](../25-BackgroundProcessing/08-ReliabilityAndScale.md)).
- **Health checks + graceful shutdown** — let orchestrators route around and recover failed instances ([Ch26 §10](../26-Observability/10-HealthChecks.md)).

The libraries implement the patterns; you must apply them deliberately across the system.

---

## Quantifying "resilient enough": SLOs and error budgets

- An **SLI** (service level indicator) is a measurement, for example "the share of requests answered successfully within 300 ms".
- An **SLO** (objective) is a target for it, for example 99.9% over 30 days. That allows about **43 minutes** of "bad" time per month: the **error budget**.
- Resilience patterns spend effort where the SLO is at risk. Retries convert transient failures into successes, timeouts bound latency, circuit breakers stop cascades, and fallbacks keep a degraded answer within the SLO.

A dependency's availability caps yours. A service that synchronously calls five dependencies, each 99.9% available, is at best about **99.5%** available (0.999⁵) unless it isolates them. Resilience patterns are how you exceed that product.

## The pattern toolbox at a glance

| Pattern | Protects against | Chapter |
|---|---|---|
| Timeout | hangs, slow dependencies | [06-Timeout.md](06-Timeout.md) |
| Retry (backoff + jitter) | transient faults | [04-Retry.md](04-Retry.md) |
| Circuit breaker | hammering a failing dependency; cascades | [05-CircuitBreaker.md](05-CircuitBreaker.md) |
| Hedging | tail latency | [07-Hedging.md](07-Hedging.md) |
| Fallback | total failure of a non-critical dependency | [08-Patterns.md](08-Patterns.md) |
| Bulkhead / concurrency limiter | one dependency exhausting shared resources | [08-Patterns.md](08-Patterns.md) |
| Rate limiting | overload from callers | [18-AspNetCore/14-RateLimiting.md](../18-AspNetCore/14-RateLimiting.md) |
| Queue-based load leveling | bursts | [24-Messaging](../24-Messaging/README.md) |

---

## Common bugs
### Retrying a sustained outage

Retry helps transient blips but **piles load** on a service that's actually down, worsening and prolonging the outage. Pair retry with a **circuit breaker** (stop retrying when it's clearly down).

### Unbounded waits → cascading failure

A call with no timeout blocks a thread indefinitely when a dependency hangs; enough of these exhaust the pool and cascade. **Always timeout** outbound calls.

### No failure isolation

Without bulkheads/separate pools, one failing dependency can exhaust shared resources and take down unrelated functionality. Isolate by dependency.

### Confusing resilience with reliability

Making code "more reliable" (better testing, redundancy) doesn't handle the inevitable dependency failures — you also need resilience (retry/breaker/timeout/fallback) for graceful behavior under failure.

### Treating failure as exceptional

In distributed systems, failures are routine, not rare. Design for them as the normal case (every call can fail/be slow), not as an edge case to bolt on later.

---

## Performance notes

Resilience costs latency and load: retries multiply traffic during incidents, and hedging duplicates requests. Budget for it (retry budgets, jitter, circuit breakers that stop retries), and measure the effect through Polly's telemetry ([03-ResiliencePipeline.md](03-ResiliencePipeline.md)).

## When to use / when to avoid

- **Use** resilience strategies on every call across a process boundary: HTTP, database, cache, broker.
- **Avoid** stacking retries at every layer (client, gateway, service, SDK), which multiplies attempts during an outage, and avoid retrying operations that aren't idempotent.

---

## Summary

- **Resilience** = keeping the system working acceptably **despite** failures (recover from transient faults, isolate failing components, degrade gracefully) — distinct from **reliability** (not failing in the first place). You need both, but resilience handles the inevitable dependency failures.
- In distributed/cloud systems, **failure is the normal case** — match strategies to failure modes: **retry** (transient), **circuit breaker** (sustained), **timeout** (slow), **bulkhead** (overload), **fallback** (degrade), **hedging** (tail latency).
- The core danger is **cascading failure**: one slow/down dependency exhausts a caller's threads/pools, which exhausts *its* callers, collapsing the system. Timeouts, circuit breakers, bulkheads, and fallbacks contain the blast radius.
- Resilience is a **system design property**, not just a library: bound everything, isolate failures, degrade gracefully, design for idempotency, and use health checks + graceful shutdown.

→ Next: [02-Polly.md](02-Polly.md)
