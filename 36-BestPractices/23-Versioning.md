# Versioning

## What it is

Software changes, but **consumers depend on its current shape** — other services calling your API, other projects referencing your library. **Versioning** is how you evolve while managing that dependency: signaling what changed, letting consumers opt into new versions, and not breaking them unexpectedly. Two distinct cases: **API versioning** (HTTP APIs — multiple versions served simultaneously so clients migrate on their own schedule) and **semantic versioning** (libraries/NuGet packages — communicating the *nature* of a change so consumers know if it's safe to upgrade). The unifying principle: **a breaking change is a contract violation** — version it explicitly rather than silently breaking callers.

## Why it exists

Software that others depend on, whether HTTP clients or library consumers, can't change arbitrarily. Removing a field or a method breaks them, often silently and in production. Versioning is the **contract about change**: it tells consumers what's safe to upgrade, gives you a path to evolve, and lets old and new behavior coexist during migration.

---

## Semantic versioning (SemVer) for libraries

**SemVer** (`MAJOR.MINOR.PATCH`, e.g., `3.2.1`) encodes the *nature* of a change so consumers can reason about upgrade safety:

| Part | Increment when | Consumer impact |
|---|---|---|
| **MAJOR** | a **breaking** change | may need code changes — upgrade deliberately |
| **MINOR** | new functionality, **backward-compatible** | safe to upgrade; new features available |
| **PATCH** | backward-compatible **bug fix** | safe to upgrade |

The contract: bumping **MAJOR** signals "this may break you"; MINOR/PATCH promise backward compatibility. This lets consumers (and NuGet version ranges) upgrade safely within a major version and treat major bumps with care. **What counts as breaking** for a library: removing/renaming public members, changing signatures/behavior, altering serialization — anything a dependent's code or runtime relies on ([Ch36 API Design](README.md)). Honoring SemVer is a *promise*; violating it (a breaking change in a minor bump) erodes trust and breaks builds.

```xml
<!-- In the .csproj for a NuGet package: -->
<Version>3.2.1</Version>
<AssemblyVersion>3.0.0.0</AssemblyVersion>   <!-- often pinned to MAJOR for binding -->
```

Tools like **public API analyzers** can flag accidental breaking changes before release.

---

## API versioning for HTTP APIs

For HTTP APIs consumed by clients you don't control (or can't upgrade in lockstep), you serve **multiple versions simultaneously** so clients migrate on their own schedule. The **`Asp.Versioning`** library (the modern successor to Microsoft's API versioning) provides this:

```csharp
builder.Services.AddApiVersioning(o => {
    o.DefaultApiVersion = new ApiVersion(1, 0);
    o.AssumeDefaultVersionWhenUnspecified = true;
    o.ReportApiVersions = true;            // advertise supported versions in responses
}).AddApiExplorer(o => o.GroupNameFormat = "'v'VVV");   // for OpenAPI ([Ch04 §10])
```

### Where the version goes

Common strategies for a client to specify the version:

| Strategy | Example | Notes |
|---|---|---|
| **URL path** | `/api/v1/orders`, `/api/v2/orders` | most explicit/visible; common |
| **Query string** | `/api/orders?api-version=2.0` | easy, less RESTful-purist |
| **Header** | `api-version: 2.0` | clean URLs; less discoverable |
| **Media type** | `Accept: application/json;v=2.0` | content negotiation ([Ch18 §13](../18-AspNetCore/13-ContentNegotiation.md)) |

```csharp
[ApiVersion("1.0")] [ApiVersion("2.0")]
[Route("api/v{version:apiVersion}/orders")]
public class OrdersController : ControllerBase {
    [HttpGet, MapToApiVersion("2.0")] public IActionResult GetV2() => ...;
}
```

Whichever strategy, the goal is the same: **old and new versions coexist**, clients pick a version, and you can introduce a breaking change in `v2` without breaking `v1` consumers — then **deprecate** v1 with notice and eventually retire it. Integrate with **OpenAPI** ([Ch18 §10](../18-AspNetCore/10-OpenAPI.md)) so each version is documented.

---

## Managing breaking changes

The strategy for both APIs and libraries is to **avoid breaking changes when possible, and version them explicitly when not**:

- **Add, don't change/remove** — adding an optional property/endpoint/overload is backward-compatible (MINOR); removing/renaming/changing is breaking (MAJOR/new API version).
- **Deprecate before removing** — mark old members `[Obsolete]` (libraries) or advertise deprecation headers (`Sunset` — APIs), give consumers time/notice, *then* remove in the next major/version.
- **Tolerant readers** — clients that ignore unknown fields tolerate additive server changes (a serialization best practice — [Ch15 §05](../15-IO/05-SystemTextJson.md)).
- **Document the change** — changelogs/release notes; for APIs, advertise supported/deprecated versions (`ReportApiVersions`).

The discipline is treating the public surface (API or library) as a **contract** and changing it responsibly.

---

## HTTP API versioning with Asp.Versioning (Minimal APIs)

```csharp
// packages: Asp.Versioning.Http (+ Asp.Versioning.Mvc.ApiExplorer for OpenAPI)
builder.Services.AddApiVersioning(o =>
{
    o.DefaultApiVersion = new ApiVersion(1);
    o.AssumeDefaultVersionWhenUnspecified = true;
    o.ReportApiVersions = true;                                   // api-supported-versions / api-deprecated-versions headers
    o.ApiVersionReader = new UrlSegmentApiVersionReader();        // or HeaderApiVersionReader("api-version"), QueryStringApiVersionReader
});

var versions = app.NewApiVersionSet()
    .HasApiVersion(new ApiVersion(1))
    .HasDeprecatedApiVersion(new ApiVersion(1))                   // advertise deprecation
    .HasApiVersion(new ApiVersion(2))
    .Build();

var orders = app.MapGroup("/v{version:apiVersion}/orders").WithApiVersionSet(versions);
orders.MapGet("/{id}", GetOrderV1).MapToApiVersion(1);
orders.MapGet("/{id}", GetOrderV2).MapToApiVersion(2);
```

| Strategy | Example | Trade-off |
|---|---|---|
| URL segment | `/v2/orders` | most visible and cache-friendly; changes URLs |
| Query string | `/orders?api-version=2` | easy; somewhat hidden |
| Header | `api-version: 2` | clean URLs; harder to test in a browser |
| Media type | `Accept: application/vnd.shop.v2+json` | RESTful; most complex |

Publish a **deprecation policy** (for example "versions are supported for 12 months after their successor ships"), and signal it with `Deprecation`/`Sunset` headers and in the OpenAPI document.

## Library versioning: let the tooling catch breaking changes

```xml
<PropertyGroup>
  <Version>2.3.0</Version>
  <EnablePackageValidation>true</EnablePackageValidation>
  <PackageValidationBaselineVersion>2.2.0</PackageValidationBaselineVersion>   <!-- compare against the last release -->
</PropertyGroup>
```

**Package validation** fails the pack when the public API breaks compatibility with the baseline version (a removed member, a changed signature) without a major-version bump. Public API analyzers (`PublicAPI.Shipped.txt`) make every API change visible in code review. Remember that **binary** compatibility (existing compiled callers) and **source** compatibility (callers recompiling) are different: adding an optional parameter keeps source compatibility but breaks binary compatibility.

---

## Common bugs
### Breaking change in a minor/patch bump

Removing/changing public behavior in a MINOR/PATCH release violates SemVer and breaks consumers' builds silently. Breaking changes require a **MAJOR** bump (or a new API version).

### Not versioning a public API at all

A single unversioned API means any breaking change breaks all clients at once. Version from the start (even v1) so you can evolve to v2 without breaking v1.

### Removing without deprecating

Deleting an endpoint/member with no notice strands consumers. **Deprecate** (`[Obsolete]` / sunset headers), give a migration window, then remove.

### Versioning everything prematurely

Over-versioning (a new version for every tiny change) explodes the surface to maintain. Version when there's a **breaking** change; use additive changes for the rest.

### Forgetting OpenAPI/docs per version

Multiple API versions without per-version docs confuse consumers. Wire API versioning into OpenAPI ([Ch18 §10](../18-AspNetCore/10-OpenAPI.md)) so each version is discoverable.

---

## Performance notes

Running several API versions side by side costs maintenance, not runtime. Keep old versions as thin adapters over the current implementation (map v1 DTOs to v2 logic) rather than forking whole code paths.

## When to use / when to avoid

- **Use** explicit API versions for any HTTP API with external or many internal consumers, and SemVer plus package validation for every published library.
- **Avoid** versioning internal endpoints that are consumed only by a single frontend deployed together with them. Evolve those additively instead.

---

## Summary

- **Versioning** evolves software without breaking dependents; a **breaking change is a contract violation** — version it explicitly, don't break callers silently.
- **SemVer** (`MAJOR.MINOR.PATCH`) for libraries/NuGet communicates change nature: **MAJOR** = breaking (upgrade deliberately), **MINOR** = backward-compatible features, **PATCH** = compatible fixes — honoring it lets consumers upgrade safely; breaking what counts as the public surface ([Ch36](README.md)) requires a MAJOR bump.
- **API versioning** (**`Asp.Versioning`**) serves **multiple versions simultaneously** (via URL path/query/header/media type) so clients migrate on their own schedule — introduce breaking changes in a new version without breaking old consumers; integrate with **OpenAPI** ([Ch18 §10](../18-AspNetCore/10-OpenAPI.md)).
- Manage change by **adding rather than removing/changing**, **deprecating before removing** (`[Obsolete]`/sunset headers with notice), using **tolerant readers**, and documenting — version when there's a **breaking** change, not for every tweak.

→ Next: [24-ArchitectureAntiPatterns.md](24-ArchitectureAntiPatterns.md)
