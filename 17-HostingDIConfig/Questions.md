# Chapter 17 — Hosting, DI & Configuration — Q & A

---

### Q1. What is the Generic Host and why does it matter?

The shared application model wiring **DI, configuration, logging, and lifetime** into one object, used by web apps, console workers, and services alike. Learn it once; the same `Services`/`Configuration`/`Logging` APIs apply everywhere (ASP.NET Core's `WebApplication.CreateBuilder` is just a host specialized for HTTP).

---

### Q2. What does `RunAsync()` do?

`StartAsync()` (calls each hosted service's `StartAsync` in registration order) + waits for a shutdown signal + `StopAsync()` (reverse order, with a shutdown timeout) + dispose. It runs the app until Ctrl+C/SIGTERM.

---

### Q3. `IHostedService` vs `BackgroundService`?

`IHostedService` is the raw start/stop interface. `BackgroundService` is a base class wrapping it with an `ExecuteAsync(stoppingToken)` long-running loop — the standard base for background work. Put long work in `ExecuteAsync` (runs after startup), not `StartAsync` (which blocks startup).

---

### Q4. Why must you create a scope inside a hosted service to use a `DbContext`?

Hosted services are **singletons**; `DbContext` is **scoped**. Injecting it directly is a captive dependency. Instead, inject `IServiceProvider`/`IServiceScopeFactory` and `CreateScope()`/`CreateAsyncScope()` per work item, resolving the `DbContext` from that scope — mimicking a per-request scope.

---

### Q5. The three service lifetimes?

**Singleton** (one per app — must be thread-safe), **Scoped** (one per scope/request — for per-request state like `DbContext`), **Transient** (one per resolution — lightweight, stateless). Default to Singleton for stateless services, Scoped for per-request state, Transient for fresh isolated instances.

---

### Q6. What is a captive dependency?

A longer-lived service depending on a shorter-lived one (e.g., a Singleton injecting a Scoped `DbContext`), which traps the scoped service for the app's lifetime — breaking per-request semantics and thread-safety. Rule: depend only on **equal-or-longer** lifetimes. Scope validation catches it in Development.

---

### Q7. What's a "scope" and when is one created automatically?

A bounded region with its own scoped instances. ASP.NET Core creates **one scope per HTTP request** automatically (so Scoped = per-request). Outside web requests you create scopes manually with `CreateScope()`/`CreateAsyncScope()`; the scope's disposal disposes its scoped + transient-disposable services.

---

### Q8. Which injection forms does the built-in container support?

**Constructor injection only** (by design — explicit). No property or method injection. Declare dependencies as constructor parameters (primary constructors are ideal); keep constructors cheap (capture deps, no I/O).

---

### Q9. `GetService` vs `GetRequiredService` vs `GetServices`?

`GetService<T>()` returns `null` if unregistered; `GetRequiredService<T>()` throws (preferred — loud, early failures); `GetServices<T>()` returns all registrations of `T` as `IEnumerable<T>`.

---

### Q10. Why keep constructors cheap?

The container constructs objects during resolution; I/O or heavy work in a constructor blocks resolution, hurts startup, and complicates testing. Capture dependencies only; do work in methods, or inject a `Func<T>`/`Lazy<T>` for on-demand creation.

---

### Q11. Who disposes services, and what's the transient-disposable trap?

The container disposes what it creates: **singletons** with the root provider, **scoped** with their scope. **Transient `IDisposable`s resolved from the root provider are rooted by it and live until app shutdown** (a leak) — resolve disposables within a scope. Instances you provide via `AddSingleton<T>(instance)` are not disposed by the container.

---

### Q12. How do you register a generic family in one line?

Open generic registration: `services.Add...(typeof(IRepository<>), typeof(EfRepository<>))`. The container closes the implementation for each requested `T` (`IRepository<Order>` → `EfRepository<Order>`). Powers generic repositories, validators, MediatR handlers, and `ILogger<T>`.

---

### Q13. How do you override one closed type while keeping an open generic default?

Register the open generic plus a specific closed registration: the closed one (`AddScoped<IRepository<AuditLog>, AuditLogRepository>()`) wins for that type; all others fall back to the open generic. Useful when most entities share a generic repo but one needs custom behavior.

---

### Q14. What are keyed services and when use them?

`.NET 8+` feature to register multiple implementations of one interface under **keys** and resolve a specific one (`AddKeyedSingleton<INotifier, EmailNotifier>("email")` + `[FromKeyedServices("email")]`). Use for genuine variants of one abstraction (channels, backends, strategies). Keyed and keyless registrations are separate.

---

### Q15. How do you decorate a service with the built-in container?

It has no `Decorate` API — use **Scrutor's** `services.Decorate<IFoo, FooDecorator>()` or a **manual factory** that builds the chain. Order matters (last decorate = outermost); match decorator lifetimes to the wrapped service.

---

### Q16. How does configuration layering work?

Multiple providers merge into one `IConfiguration`, with **later sources overriding earlier**: appsettings.json → appsettings.{Environment}.json → User Secrets (dev) → environment variables → command-line args. This enables defaults-then-overrides per environment.

---

### Q17. Where do hierarchical config keys differ between JSON and env vars?

JSON nesting uses `:` (`Worker:MaxRetries`); environment variables use `__` (double underscore: `Worker__MaxRetries`) for cross-platform compatibility.

---

### Q18. Where should secrets live?

**Never in `appsettings.json`** (it's committed). Local dev → **User Secrets** (`dotnet user-secrets`); production → **environment variables** (injected by the orchestrator) or a **secret store** (Azure Key Vault, etc.) added as a config provider.

---

### Q19. Why prefer the Options pattern over injecting `IConfiguration`?

Typed (properties not magic strings — typos are compile errors), validatable (fail fast at startup), testable (`Options.Create(new T{...})`), and encapsulated (a service depends on *its* options, not the whole config). Reserve raw `IConfiguration` for occasional reads.

---

### Q20. `IOptions<T>` vs `IOptionsSnapshot<T>` vs `IOptionsMonitor<T>`?

`IOptions<T>` — singleton, value computed once (default). `IOptionsSnapshot<T>` — scoped, recomputed per request (reflects reloads; **don't inject into singletons**). `IOptionsMonitor<T>` — singleton, live `CurrentValue` + `OnChange` (use in singletons/background services needing live reload).

---

### Q21. Why can't you inject `IOptionsSnapshot<T>` into a singleton?

`IOptionsSnapshot<T>` is **scoped**; a singleton consuming it is a captive dependency. Use `IOptionsMonitor<T>` (singleton, live value) in singletons and background services.

---

### Q22. What are named options for?

Multiple configurations of the same options type (e.g., per-tenant, per-endpoint): `Configure<EndpointOptions>("primary", ...)` and retrieve via `monitor.Get("primary")`. Useful for multi-tenant/multi-endpoint scenarios.

---

### Q23. Why use message templates instead of string interpolation in logging?

Templates (`"Order {OrderId} placed", id`) capture **structured, queryable fields** and skip formatting when the level is filtered out. Interpolation (`$"Order {id}..."`) collapses to a flat string (no structured data) and formats even when filtered. Always use named placeholders + args.

---

### Q24. What is a log scope?

`logger.BeginScope("...{OrderId}...", id)` attaches structured properties to **every log written within it** (flowing across awaits via `AsyncLocal`), so you correlate all logs of one operation without repeating IDs. ASP.NET Core auto-creates a per-request scope and correlates with the current trace.

---

### Q25. Why use `[LoggerMessage]` source generation?

It emits allocation-free, pre-compiled logging methods (no boxing of value-type args, no per-call template parsing) — ideal for hot log paths and AOT-friendly. The generic `Log*` extension methods allocate/parse per call.

---

### Q26. Why validate options at startup, and how?

To **fail fast** on misconfiguration with a clear message instead of a cryptic runtime error deep in a request. Use `AddOptions<T>().Bind(...).ValidateDataAnnotations().Validate(predicate, msg).ValidateOnStart()`. `ValidateOnStart()` makes the host refuse to start on invalid config (caught by CI/health checks before serving traffic).

---

### Q27. Difference between options validation, guard clauses, and request validation?

**Options validation** ensures the *app is configured correctly* (startup). **Guard clauses** (`ArgumentNullException.ThrowIfNull`) catch *programmer errors* (method args). **Request/model validation** (DataAnnotations/FluentValidation in ASP.NET) checks *user input* and returns 400. Different boundaries, different tools.

---

## Configuration & Options in depth

---

### Q28. What is `IConfiguration`'s data model?

A **flat dictionary of string key → string value**. Hierarchy is expressed by `:`-delimited keys (`Logging:LogLevel:Default`), arrays by numeric index keys (`Servers:0`, `Servers:1`). Everything is a string at the core; binding/typed access converts on the way out.

---

### Q29. How is hierarchy and arrays represented in the flat model?

Sections use the `:` separator (`Smtp:Host`). Arrays use integer-index segments (`Hosts:0`, `Hosts:1`). `GetSection("Smtp")` returns a sub-view; `GetChildren()` enumerates immediate children — so `Hosts:0/1/2` enumerate as an array when bound to a `List<string>`.

---

### Q30. What is the provider model and the default provider order?

Configuration is assembled from ordered **providers**, each contributing key/value pairs; **later providers override earlier ones** for the same key. The default web host order is: `appsettings.json` → `appsettings.{Environment}.json` → User Secrets (Development) → environment variables → command-line arguments. Command line wins.

---

### Q31. How do you override a nested config value with an environment variable?

Use the key path with `__` (double underscore) as the separator (since `:` isn't valid in env var names on all platforms): `Smtp__Port=587` overrides `Smtp:Port`. The environment variable provider translates `__` to `:`.

---

### Q32. Why does environment-specific layering work the way it does?

`appsettings.{Environment}.json` is added *after* `appsettings.json`, so it overrides only the keys it specifies; unspecified keys fall through to the base file. The environment comes from `ASPNETCORE_ENVIRONMENT`/`DOTNET_ENVIRONMENT`. This lets a base file hold shared config and per-environment files hold just the deltas.

---

### Q33. What's the array-override edge case?

Arrays bind by **index key**, and providers merge by key — they don't replace whole arrays. So if the base file has a 3-element array and an override file supplies only index 0, you get the override's index 0 plus the base's indices 1 and 2 (a merge, not a replacement). To fully replace an array, clear it or use a representation that doesn't merge surprisingly.

---

### Q34. What reloads when `appsettings.json` changes, and what doesn't?

With `reloadOnChange: true`, the JSON file provider watches the file and rebuilds configuration on change, firing `IChangeToken`. `IConfiguration[...]` reads and `IOptionsMonitor<T>.CurrentValue` reflect the new values. `IOptions<T>` does **not** (read once). Things bound only at startup (DI registrations, the listening URL, etc.) also don't change.

---

### Q35. What does `OptionsBuilder<T>` (`AddOptions<T>()`) give you?

A fluent chain over an options type: `.Bind(section)`, `.Configure(...)`, `.Configure<TDep>(...)` (dependency-aware), `.ValidateDataAnnotations()`, `.Validate(predicate, msg)`, `.ValidateOnStart()`. It's the modern, fuller setup vs the basic `Configure<T>(section)` — especially when you need validation or dependency-aware configuration.

---

### Q36. What is `Configure<TDep>` and `PostConfigure`?

`Configure<TDep1,...>((opts, dep) => ...)` configures options using other DI services (up to 5 dependencies) — e.g., compute a path from `IHostEnvironment`. `PostConfigure<T>` runs **after** all `Configure` actions — for final defaults/normalization that must win regardless of order (e.g., "if no value set, use a default").

---

### Q37. What are the three options-validation mechanisms?

`ValidateDataAnnotations()` (attributes — `[Required]`/`[Range]`/...), `.Validate(predicate, message)` (cross-field rules in code), and `IValidateOptions<T>` (a DI service — dependency-aware, multiple messages, named-options support). Use the simplest that expresses your rules.

---

### Q38. Why is `ValidateOnStart()` essential?

Without it, options validation runs **lazily on first `.Value` access** — so misconfiguration surfaces whenever that code path first runs, often in production. `ValidateOnStart()` forces validation **at host startup**, turning bad config into an immediate boot failure (fail fast) that the deployment system catches.

---

### Q39. Does a binding key/property mismatch throw?

No. Binding is by name (case-insensitive); an unmatched key/property **silently leaves the default**. This is why validation (`[Required]` + `ValidateOnStart`) matters — it converts "silently defaulted" into a loud failure.

---

### Q40. Why must secrets never be in `appsettings.json` or git?

The repo (and its history) can leak; public repos are scraped within minutes. Because git history persists, a committed secret must be **rotated** (invalidated), not merely deleted. Keep secrets out from the start.

---

### Q41. How do you handle secrets in local development?

**User Secrets** (`dotnet user-secrets set ...`): stored in your user profile *outside* the project, auto-loaded by the host in the Development environment, layered to override `appsettings.json`. They're not encrypted (just out-of-repo) and are dev-only.

---

### Q42. How do you handle secrets in production?

A dedicated **secret manager** (e.g., Azure Key Vault) integrated as a configuration provider — secrets read as ordinary `IConfiguration` keys. Authenticate with **managed identity** (`DefaultAzureCredential`) so there's no secret stored in the app to leak.

---

### Q43. What problem does managed identity solve?

The bootstrap problem: reading secrets needs a credential, which is itself a secret. Managed identity gives the app a platform-managed identity that Azure AD authenticates without any credential in code/config — the chain of secrets terminates at the platform. `DefaultAzureCredential` uses it in prod and falls back to your dev login locally.

---

### Q44. How do you pick up a rotated secret without a redeploy?

Configure the secret provider (e.g., Key Vault) to reload on an interval, and read via `IOptionsMonitor<T>` (live) rather than `IOptions<T>` (read-once) so the rotated value is reflected. Don't poll too aggressively (cost/latency).

---

### Q45. Can you write a custom configuration provider? When?

Yes — implement `IConfigurationSource` + `IConfigurationProvider` (or derive from `ConfigurationProvider`). Use it for a source the built-ins don't cover (a database, a remote config service, a bespoke file format). The provider populates the flat key/value `Data` dictionary; the rest of the pipeline treats it like any other source.

---

### Q46. What is `IChangeToken` and how does reload use it?

`IChangeToken` is a one-shot change-notification primitive: it exposes `HasChanged` and `RegisterChangeCallback`. Reloadable providers watch their source and trigger a fresh token on change; the options system registers callbacks to rebuild `IOptionsMonitor` values and fire `OnChange`. It's the plumbing behind reload-on-change.

---

→ Next: [Coding.md](Coding.md)
