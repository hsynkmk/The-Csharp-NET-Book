# Spring 03 — Spring Data JPA (vs EF Core)

> Maps to [EF Core](../../37-Study/17-EFCore.md). JPA/Hibernate is the ORM; **Spring Data repositories** generate queries from method names. The N+1 and tracking concepts carry over, with different names.

---

## ⚡ TL;DR

1. **JPA is the spec, Hibernate is the implementation** (≈ EF Core). You map entities with `@Entity`/`@Id` annotations instead of `DbContext` + Fluent API/conventions.
2. **Repositories replace `DbSet` + LINQ.** Extend `JpaRepository<T, ID>` and you get CRUD for free; add queries by **method-name conventions** (`findByEmailAndActiveTrue`) or `@Query`.
3. **The `EntityManager` ≈ `DbContext`**: a unit of work with a persistence context (first-level cache) and **change tracking** that flushes on transaction commit.
4. **`@Transactional`** demarcates units of work (≈ `SaveChanges` boundary + EF transaction). Dirty entities are auto-flushed — you often don't call `save()` for updates.
5. **N+1, lazy loading, and tracking pitfalls are the same hazards** — plus a JPA-specific one: `LazyInitializationException` when you touch a lazy relation outside a transaction.

---

## EF Core → Spring Data JPA mapping

| EF Core | Spring Data JPA |
|---|---|
| `DbContext` | `EntityManager` (+ repositories) |
| `DbSet<T>` | `JpaRepository<T, ID>` |
| `[Table]`, conventions | `@Entity`, `@Table` |
| `[Key]` | `@Id` (+ `@GeneratedValue`) |
| `[Column]` | `@Column` |
| `HasOne/HasMany` (Fluent) | `@ManyToOne`/`@OneToMany`/`@ManyToMany` |
| `context.Add/Update/Remove` | `repo.save/delete` |
| `SaveChanges()` | flush on `@Transactional` commit |
| LINQ `Where(...)` | derived query methods / `@Query` (JPQL) |
| `Include(x => x.Y)` | `@EntityGraph` / `JOIN FETCH` |
| `AsNoTracking()` | read in a closed tx / DTO projection |
| migrations (`dotnet ef`) | Flyway / Liquibase |
| `FromSqlRaw` | `@Query(nativeQuery = true)` |
| optimistic concurrency `[Timestamp]` | `@Version` |
| change tracking | persistence-context dirty checking |

---

## ✅ Same as C#

- Code-first entity mapping, relationships, cascades, lazy vs eager loading.
- Unit-of-work + identity map (first-level cache) semantics.
- Optimistic concurrency via a version column.
- The **N+1 query problem** and the fix (fetch joins / projections).
- Migrations as versioned, ordered schema changes (just a different tool).

---

## 🔀 Key differences

### 1. Entity mapping

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerId;

    @ManyToOne(fetch = FetchType.LAZY)            // lazy by default for *ToOne is EAGER — override it!
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private long version;                          // optimistic concurrency

    protected Order() {}                           // JPA needs a no-arg ctor
    // getters/setters or Lombok @Getter/@Setter
}
```

JPA entities are **mutable classes with a no-arg constructor** — *not* records (records are
immutable and have no no-arg ctor). Use records for DTOs, classes for entities.

### 2. Repositories — CRUD + derived queries

```java
public interface OrderRepository extends JpaRepository<Order, Long> {

    // query derived from the method NAME — no body, no LINQ
    List<Order> findByCustomerIdAndStatus(String customerId, Status status);
    Optional<Order> findFirstByCustomerIdOrderByCreatedAtDesc(String customerId);
    long countByStatus(Status status);
    boolean existsByCustomerId(String customerId);

    // explicit JPQL when names get unwieldy
    @Query("select o from Order o where o.total > :min")
    List<Order> findExpensive(@Param("min") BigDecimal min);

    // native SQL
    @Query(value = "select * from orders where total > :min", nativeQuery = true)
    List<Order> findExpensiveNative(BigDecimal min);
}
```

```csharp
// EF Core equivalent
var orders = await db.Orders
    .Where(o => o.CustomerId == id && o.Status == status)
    .ToListAsync();
```

You inject the repository (`OrderRepository`) — Spring generates the implementation at
startup. `JpaRepository` already provides `save`, `findById`, `findAll`, `deleteById`,
paging, and sorting.

### 3. Transactions & dirty checking (the `SaveChanges` analog)

```java
@Service
public class OrderService {
    private final OrderRepository repo;
    public OrderService(OrderRepository repo) { this.repo = repo; }

    @Transactional
    public void markShipped(Long id) {
        Order order = repo.findById(id).orElseThrow();
        order.setStatus(Status.SHIPPED);          // NO save() needed — dirty entity flushes on commit
    }

    @Transactional
    public Order place(CreateOrder cmd) {
        return repo.save(new Order(cmd));         // save() needed for NEW entities
    }
}
```

Inside a `@Transactional` method the entity is *managed*; Hibernate tracks changes and
flushes at commit — like EF's change tracker calling `SaveChanges`. For new entities you call
`save()`; for loaded-and-modified ones you usually don't.

### 4. The N+1 problem and fetch strategies

```java
// N+1: loading orders then touching order.getCustomer() per row fires a query each
List<Order> orders = repo.findAll();
orders.forEach(o -> log.info(o.getCustomer().getName()));   // 1 + N queries!

// Fix 1: fetch join in JPQL
@Query("select o from Order o join fetch o.customer")
List<Order> findAllWithCustomer();

// Fix 2: entity graph
@EntityGraph(attributePaths = "customer")
List<Order> findAll();
```

Same problem and fixes as EF Core's `Include`. The JPA-specific extra hazard:

```java
// LazyInitializationException — touching a LAZY relation after the tx/session closed
Order o = repo.findById(id).orElseThrow();   // tx ends here if not @Transactional
o.getLines().size();                          // ❌ throws: no session to lazy-load
```

Fix by fetching eagerly when you need it, mapping to a **DTO projection** inside the
transaction, or keeping the operation `@Transactional`. (Don't reach for "open session in
view" — it's an anti-pattern.)

### 5. Projections (the `AsNoTracking` + Select analog)

```java
// interface projection — selects only needed columns, no managed entity
public interface OrderSummary {
    Long getId();
    BigDecimal getTotal();
}
List<OrderSummary> findByStatus(Status status);

// or a DTO/record projection via JPQL constructor expression
@Query("select new com.x.OrderDto(o.id, o.total) from Order o")
List<OrderDto> summaries();
```

Projections avoid loading full entities and dirty tracking — the read-optimized path (≈
`AsNoTracking().Select(...)`).

### 6. Migrations: Flyway / Liquibase

There's no `dotnet ef migrations`. The standard tools are **Flyway** (versioned SQL scripts,
`V1__init.sql`, `V2__add_column.sql`) or **Liquibase** (XML/YAML/SQL changesets). Spring Boot
auto-runs them on startup. Hibernate's `ddl-auto=update` exists for dev only — **never** use
auto-DDL in production; use Flyway/Liquibase.

---

## 🪤 Traps for C# developers

- **`@ManyToOne`/`@OneToOne` default to EAGER** — the opposite of intuition; set `fetch = LAZY` or you eager-load half the graph.
- **`LazyInitializationException`** — touching a lazy relation outside a transaction throws; this has no EF equivalent (EF returns null/throws differently). Fetch or project inside the tx.
- **Entities can't be records** — JPA needs a mutable class + no-arg constructor.
- **`@Transactional` only works on Spring-managed beans via proxies** — self-invocation (`this.method()`) and `private`/`final` methods bypass it (see [../13-Reflection-Annotations.md](../13-Reflection-Annotations.md)).
- **You often don't call `save()` for updates** — dirty checking flushes automatically; redundant `save()` is harmless but reveals C# habits. New entities *do* need `save()`.
- **`equals`/`hashCode` on entities with generated IDs is subtle** — base it on a business key, not the auto-ID, to avoid breaking `Set`s before persistence.
- **N+1 is silent** — enable SQL logging (`spring.jpa.show-sql` / `hibernate.format_sql`) and watch query counts.
- **`ddl-auto=update` in prod** corrupts schemas — use Flyway/Liquibase.
- **No `IQueryable` composition** — you can't chain LINQ-style query fragments; queries are method names, JPQL, or the Criteria API/QueryDSL/Specifications.

---

## 🎯 Idiom shift

- Map **mutable entity classes** with JPA annotations; use **records only for DTOs/projections**.
- Get queries from **derived method names** first, `@Query` (JPQL) when needed, native SQL as last resort.
- Wrap units of work in **`@Transactional`**; rely on **dirty checking** instead of calling save for every change.
- Default `*ToOne` relations to **`LAZY`** and solve N+1 with **fetch joins / `@EntityGraph` / DTO projections**.
- Manage schema with **Flyway/Liquibase**, never production auto-DDL.

→ Next: [04-Security.md](04-Security.md)
