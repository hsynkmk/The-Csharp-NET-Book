# Chapter 36 — Best Practices, Idioms & Architecture

> The opinions that come with experience, from the line of code up to the shape of a whole system. Part A covers the code: style, design principles, patterns, API design, error handling, async and collection idioms, immutability, equality, defensive programming and anti-patterns. Part B covers architecture: solution layout, domain modelling, repositories, CQRS, domain events, vertical slices, multi-tenancy, feature flags, versioning and architecture-level anti-patterns. Read it after everything else.

**Prerequisites**: the rest of the book.

**Time to read**: ~14–16 hours.

---

## What's in this chapter

The files are grouped below by theme in a sensible reading order. (File numbers reflect the order they were added; follow the `→ Next` links to read straight through.)

## Part A — Code-level practices

### Style & conventions
| File | What it covers |
|---|---|
| [01-NamingConventions.md](01-NamingConventions.md) | PascalCase / camelCase / `_camelCase` — when to use each, acronym rules, async suffix, framework conventions. |
| [02-CodingGuidelines.md](02-CodingGuidelines.md) | File organization, member ordering, `var` usage, braces, comment philosophy, small methods, modern idioms. |

### Design principles & patterns
| File | What it covers |
|---|---|
| [10-SOLID.md](10-SOLID.md) | The five SOLID principles in idiomatic C#, with examples — and when *not* to over-apply them. |
| [11-DesignPatterns.md](11-DesignPatterns.md) | GoF patterns in modern C#; which the language/BCL made obsolete (`yield`, `Lazy<T>`, `event`, `record`) and which still earn their keep. |
| [12-DependencyInjection.md](12-DependencyInjection.md) | DI as a design principle: constructor injection, composition root, pure DI, lifetimes, service-locator anti-pattern. |
| [04-ApiDesign.md](04-ApiDesign.md) | Public-API rules, breaking changes, exception design, parameter ordering, Try-pattern, return/accept types. |

### Correctness
| File | What it covers |
|---|---|
| [13-ErrorHandling.md](13-ErrorHandling.md) | Strategy: exceptions vs result types, exception design, where to catch, stack preservation, validation, logging once. |
| [14-Equality.md](14-Equality.md) | `Equals`/`GetHashCode` correctness, records, `IEquatable<T>`, `IEqualityComparer<T>`, immutable keys, hashing pitfalls. |
| [08-DefensiveProgramming.md](08-DefensiveProgramming.md) | `ArgumentNullException.ThrowIfNull`, `ObjectDisposedException.ThrowIf`, guard clauses, fail-fast, NRT as a tool. |

### Idioms
| File | What it covers |
|---|---|
| [05-AsyncIdioms.md](05-AsyncIdioms.md) | The `*Async` suffix, CancellationToken last + forwarded (request/shutdown/linked tokens), ConfigureAwait in libraries, sync-over-async and thread-pool starvation at scale. |
| [06-CollectionIdioms.md](06-CollectionIdioms.md) | Accept `IEnumerable<T>`, return `IReadOnlyList<T>`, empty-not-null, right collection for the job, `TryGetValue`. |
| [07-ImmutabilityPatterns.md](07-ImmutabilityPatterns.md) | Records vs `init`/`required` vs builders, `ImmutableArray` vs `ImmutableList`, shallow-immutability traps, when it's overkill. |
| [03-PerformanceIdioms.md](03-PerformanceIdioms.md) | Measure first; `Span<T>`/`stackalloc`/`ArrayPool`, avoid boxing/LINQ in hot paths, struct enumerators, JIT-friendly code. |

### Pulling it together
| File | What it covers |
|---|---|
| [09-CommonAntiPatterns.md](09-CommonAntiPatterns.md) | God classes, primitive obsession, anemic models, magic strings, service locator, `async void`, sync-over-async, swallowed exceptions, `throw ex;`, and the fixes. |

## Part B — Architecture

| File | What it covers |
|---|---|
| [15-SolutionLayout.md](15-SolutionLayout.md) | Solution structure for monoliths, modular monoliths and microservices; `src/`, `tests/`, Clean/Onion dependency rule. |
| [16-DomainPersistence.md](16-DomainPersistence.md) | Separating domain from persistence; rich vs anemic models; aggregates. |
| [17-RepositoryUnitOfWork.md](17-RepositoryUnitOfWork.md) | When a repository earns its keep, and when EF Core's `DbContext` already is one. |
| [18-CQRS.md](18-CQRS.md) | Command/query separation, the CQRS spectrum, mediators, when CQRS is overkill. |
| [19-DomainEvents.md](19-DomainEvents.md) | Domain vs integration events; raising and dispatching; the outbox pattern. |
| [20-VerticalSlices.md](20-VerticalSlices.md) | Vertical slice architecture as an alternative to horizontal layers. |
| [21-MultiTenancy.md](21-MultiTenancy.md) | Tenant per row, per schema, per database; isolation risks. |
| [22-FeatureFlags.md](22-FeatureFlags.md) | Toggling features in production with Microsoft.FeatureManagement. |
| [23-Versioning.md](23-Versioning.md) | HTTP API versioning (`Asp.Versioning`) and SemVer for libraries. |
| [24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md) | Distributed monoliths, shared databases, fat controllers, generic repositories, and their replacements. |
| [25-CodeOrganization.md](25-CodeOrganization.md) | Folders and namespaces within a project, feature folders, `internal` by default. |

### Practice
| File | What it covers |
|---|---|
| [Questions.md](Questions.md) | Questions across code-level idioms and architecture. |
| [Coding.md](Coding.md) | Refactoring problems: take bad code and make it good; refactor an anemic model, introduce CQRS, extract a vertical slice. |

→ Begin: [01-NamingConventions.md](01-NamingConventions.md)
