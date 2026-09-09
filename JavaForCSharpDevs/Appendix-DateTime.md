# Appendix — Date & Time (`java.time`)

> No single C# chapter maps here, but date/time is a top friction point. `DateTime`/`DateTimeOffset`/`TimeSpan` become the **`java.time`** package (a.k.a. JSR-310) — which is essentially **NodaTime baked into the JDK**.

---

## ⚡ TL;DR

1. **`java.time` is the modern API** (Java 8+). The old `java.util.Date`/`Calendar`/`SimpleDateFormat` are mutable, broken, and not thread-safe — **avoid them** the way you'd avoid `BinaryFormatter`.
2. **There's no single `DateTime`.** The type you pick encodes *what you actually know*: `LocalDateTime` (no zone), `Instant` (a UTC timestamp), `ZonedDateTime`/`OffsetDateTime` (with zone/offset). This is closer to NodaTime than to `DateTime`.
3. **`TimeSpan` splits in two:** `Duration` (machine time — seconds/nanos) and `Period` (human time — years/months/days).
4. **Everything is immutable** (like `DateTime`) — every "mutation" returns a new instance. Operations read fluently: `now.plusDays(3)`.
5. **Formatting is `DateTimeFormatter`** (immutable, thread-safe) — not `ToString(format)`/`SimpleDateFormat`.

---

## C# → Java mapping

| C# / .NET | Java (`java.time`) | Meaning |
|---|---|---|
| `DateTime` (Unspecified/Local) | `LocalDateTime` | date + time, **no** zone |
| `DateOnly` | `LocalDate` | date only |
| `TimeOnly` | `LocalTime` | time only |
| `DateTimeOffset` | `OffsetDateTime` | date + time + UTC offset |
| `DateTime` (Utc) / Unix timestamp | `Instant` | a point on the UTC timeline |
| (NodaTime `ZonedDateTime`) | `ZonedDateTime` | date + time + time-zone (DST-aware) |
| `TimeSpan` (elapsed) | `Duration` | hours/min/sec/nanos |
| `TimeSpan` (calendar span) | `Period` | years/months/days |
| `TimeZoneInfo` | `ZoneId` / `ZoneOffset` | time zone / fixed offset |
| `DateTime.Now` | `LocalDateTime.now()` | local wall clock |
| `DateTime.UtcNow` | `Instant.now()` | current UTC instant |
| `DateTime.Today` | `LocalDate.now()` | today's date |
| `Stopwatch` | `System.nanoTime()` / `Instant` + `Duration` | elapsed timing |
| `dt.ToString("yyyy-MM-dd")` | `dt.format(DateTimeFormatter…)` | formatting |
| `DateTime.Parse` | `LocalDateTime.parse` / formatter | parsing |
| `dt.AddDays(3)` | `dt.plusDays(3)` | arithmetic |
| `TimeSpan.FromMinutes(5)` | `Duration.ofMinutes(5)` | construct a span |

---

## ✅ Same as C#

- Immutable value types; arithmetic returns new instances.
- Distinct concepts for "wall clock without zone" vs "absolute instant" (mirrors `DateTime.Kind`/`DateTimeOffset`, just made explicit per-type).
- ISO-8601 is the default string format.
- Comparison/ordering, `isBefore`/`isAfter` (≈ `<`/`>`), and range/elapsed calculations.
- Time-zone database (IANA/tz) under the hood.

---

## 🔀 Key differences

### 1. Pick the type by what you actually know

```csharp
// C# — one DateTime tries to be everything; Kind is a footgun
DateTime wall   = DateTime.Now;          // local, but Kind often lost on round-trip
DateTime utc    = DateTime.UtcNow;
DateTimeOffset o = DateTimeOffset.Now;   // the "do it right" type
```

```java
// Java — the type names the concept, so ambiguity is impossible
LocalDateTime wall = LocalDateTime.now();          // "2026-06-28T14:30", no zone — for display/forms
Instant       now  = Instant.now();                // absolute UTC timestamp — store THIS in the DB
ZonedDateTime zdt  = ZonedDateTime.now(ZoneId.of("Europe/Istanbul"));  // zone + DST aware
OffsetDateTime odt = OffsetDateTime.now();         // fixed offset, no DST rules
LocalDate     today = LocalDate.now();             // 2026-06-28
LocalTime     time  = LocalTime.of(9, 30);         // 09:30
```

Rule of thumb: **store `Instant` (UTC), display `ZonedDateTime`, model calendar dates with
`LocalDate`.** Reaching for `LocalDateTime` to represent "an event that happened" is the most
common mistake — it has no zone, so it's ambiguous across DST/regions.

### 2. `Duration` (machine) vs `Period` (human)

```java
Duration d = Duration.ofHours(2).plusMinutes(30);     // 2h30m of elapsed time
d.toMinutes();                                          // 150
Duration between = Duration.between(start, end);        // Instant/time-based gap

Period p = Period.of(1, 2, 10);                        // 1 year, 2 months, 10 days
LocalDate due = LocalDate.now().plus(p);
Period age = Period.between(birthDate, LocalDate.now());// p.getYears() etc.
```

`TimeSpan` conflates both; Java separates them because "1 month" isn't a fixed number of
seconds (DST, varying month lengths). Use `Duration` for timeouts/elapsed, `Period` for
calendar arithmetic.

### 3. Arithmetic & conversions

```java
LocalDate nextWeek = LocalDate.now().plusWeeks(1).minusDays(2);
Instant later = Instant.now().plus(Duration.ofDays(3));

// convert between concepts (always explicit — no hidden zone assumptions)
Instant i = zdt.toInstant();
ZonedDateTime z = instant.atZone(ZoneId.of("UTC"));
LocalDate date = zdt.toLocalDate();

// TemporalAdjusters for "last day of month", "next Monday", etc.
LocalDate eom = LocalDate.now().with(TemporalAdjusters.lastDayOfMonth());
LocalDate nextMon = LocalDate.now().with(TemporalAdjusters.next(DayOfWeek.MONDAY));
```

### 4. Formatting & parsing (immutable, thread-safe)

```java
DateTimeFormatter fmt = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm");
String s = LocalDateTime.now().format(fmt);                 // ≈ dt.ToString("yyyy-MM-dd HH:mm")
LocalDateTime back = LocalDateTime.parse("2026-06-28 14:30", fmt);

// ISO by default
Instant.parse("2026-06-28T11:30:00Z");
LocalDate.parse("2026-06-28");

// locale-aware
DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(Locale.US);
```

Unlike `SimpleDateFormat` (mutable, not thread-safe — a classic Java bug source),
`DateTimeFormatter` is immutable and safe to share as a `static final` constant.

### 5. Timing elapsed work (`Stopwatch` analog)

```java
long start = System.nanoTime();
doWork();
long elapsedMs = (System.nanoTime() - start) / 1_000_000;

// or with the time API
Instant t0 = Instant.now();
doWork();
Duration took = Duration.between(t0, Instant.now());
```

Use `System.nanoTime()` for measuring elapsed time (monotonic); never subtract
`Instant.now()`/wall-clock for precise benchmarking (use JMH — see [10-MemoryPerformance](10-MemoryPerformance.md)).

### 6. Interop: JSON, JPA, Spring

```java
// Jackson needs the JavaTimeModule to serialize java.time as ISO strings (see 14-IO-Serialization)
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);   // emit "2026-06-28T…", not epoch
```

In Spring Boot the `JavaTimeModule` is auto-registered. JPA/Hibernate maps `java.time` types
to SQL columns natively (`LocalDate` → `DATE`, `Instant`/`OffsetDateTime` → `TIMESTAMP`); see
[Spring/03-SpringData-JPA](Spring/03-SpringData-JPA.md).

---

## 🪤 Traps for C# developers

- **Don't use `java.util.Date`/`Calendar`/`SimpleDateFormat`** — they're legacy, mutable, and `SimpleDateFormat` is not thread-safe. Use `java.time`.
- **`LocalDateTime` has no zone** — it is *not* `DateTime.UtcNow`. Using it for timestamps loses zone info and breaks across DST/regions. Store `Instant`.
- **`Month` is 1-based** in `java.time` (January = 1) — unlike the old `Calendar` (0-based) and unlike JS. Use the `Month` enum to be safe.
- **`Duration` vs `Period` confusion** — `Duration.ofDays(1)` is exactly 24h; across a DST boundary that's *not* "the same wall-clock time tomorrow." Use `Period`/`ZonedDateTime` for calendar-day arithmetic.
- **`Instant` has no concept of "local date"** — you must `.atZone(...)` first; calling `getDayOfMonth()`-style logic needs a zone.
- **Formatter pattern letters differ slightly** from .NET — e.g. `yyyy` year, `MM` month, `dd` day, `HH` 24h hour, `hh` 12h, `mm` minutes, `ss` seconds, `a` am/pm. Reusing a .NET format string can misbehave (`tt`→`a`).
- **Parsing throws `DateTimeParseException`** (unchecked) — handle malformed input.
- **Time zone IDs are IANA** (`Europe/Istanbul`), not Windows names (`Turkey Standard Time`) — converting from C#/Windows zone names needs a mapping.

---

## 🎯 Idiom shift

- Default to **`java.time`**; treat `Date`/`Calendar` as legacy you only touch at old API boundaries.
- **Store and transmit `Instant` (UTC)**, display with `ZonedDateTime`, model calendar dates with `LocalDate` — let the *type* express the meaning.
- Use **`Duration`** for elapsed/timeouts, **`Period`** for calendar spans.
- Keep **`DateTimeFormatter`** instances as shared `static final` constants (they're thread-safe).
- Register the **`JavaTimeModule`** for JSON (auto in Spring Boot) and lean on native JPA mapping.

← Back to the [guide home](README.md) · related: [02-Fundamentals](02-Fundamentals.md), [14-IO-Serialization](14-IO-Serialization.md)
