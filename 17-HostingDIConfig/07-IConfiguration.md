# IConfiguration

## What it is

`IConfiguration` is the unified abstraction for reading settings, no matter where they come from: JSON files, environment variables, command-line arguments, User Secrets, or a vault such as Azure Key Vault. The model is deliberately simple. It is a **flat dictionary of string keys to string values**. Hierarchy is expressed with `:`-delimited keys, and every **provider** contributes key/value pairs to one merged view.

```csharp
string? cs = config["ConnectionStrings:Default"];                          // indexer: always string or null
int retries = config.GetValue<int>("Worker:MaxRetries", defaultValue: 3);  // typed, with a default
IConfigurationSection worker = config.GetSection("Worker");               // a sub-tree
string? db = config.GetConnectionString("Default");                       // shortcut for ConnectionStrings:Default
```

## Why it exists

Older .NET Framework apps read `app.config`/`web.config` through `ConfigurationManager`. That was a single XML source with no layering and no environment-specific overrides, and it was awkward in containers. Modern apps need:

- **defaults** committed to source control,
- **per-environment overrides** (Development / Staging / Production),
- **secrets** that never touch the repo, and
- **container-friendly** overrides through environment variables and arguments.

`IConfiguration` solves this by **layering** many sources into one view, where later sources override earlier ones. Your code reads `config["Worker:MaxRetries"]` and never needs to know which layer the value came from.

---

## The big picture: layered sources

The Generic Host (`Host.CreateApplicationBuilder`, `WebApplication.CreateBuilder`) loads a sensible default stack, in this order (later wins):

```csharp
var builder = Host.CreateApplicationBuilder(args);
// Already loaded, in this order (later wins):
//   1. appsettings.json
//   2. appsettings.{Environment}.json   (e.g. appsettings.Production.json)
//   3. User Secrets                     (Development environment only)
//   4. Environment variables
//   5. Command-line arguments
```

```
appsettings.json                 ← base defaults (committed)
  ↓ overridden by
appsettings.{Environment}.json   ← per-environment overrides
  ↓ overridden by
User Secrets                     ← local dev secrets (NOT committed; Development only)
  ↓ overridden by
Environment variables            ← container/host config; secrets in prod
  ↓ overridden by
Command-line arguments           ← highest precedence, ad-hoc overrides
```

So an environment variable overrides `appsettings.Production.json`, which overrides `appsettings.json`, and a command-line argument can override all of them. The full precedence rules, adding your own layers, and debugging "which value won" are covered in [09-ConfigLayering.md](09-ConfigLayering.md). Every provider is described in [08-ConfigProviders.md](08-ConfigProviders.md).

This file covers the **model itself**: keys, sections, arrays, binding, and the fact that every value is a string.

---

## Everything is a flat string dictionary

Under the hood, **all configuration is `string` key → `string` value**, even when it comes from nested JSON. The hierarchy collapses into `:`-delimited keys:

```json
{ "Worker": { "MaxRetries": 5, "Interval": "00:00:30" }, "Features": { "Beta": true } }
```

becomes:

```
"Worker:MaxRetries"   = "5"        (string!)
"Worker:Interval"     = "00:00:30"
"Features:Beta"       = "true"     (string!)
```

So `config["Worker:MaxRetries"]` returns the **string** `"5"`, and `GetValue<int>` parses it to `5`. This flat model is why all providers merge uniformly: each one just contributes string pairs.

It is also why the key separator matters. Code and JSON use `:`, but **environment variables use `__`** (double underscore), because `:` isn't a valid environment-variable character on every platform:

```bash
export Worker__MaxRetries=10                       # sets "Worker:MaxRetries"
export ConnectionStrings__Default="Server=prod;..." # sets "ConnectionStrings:Default"
```

Keys are **case-insensitive**: `worker:maxretries` and `Worker:MaxRetries` are the same key.

---

## Sections & navigation

```csharp
IConfigurationSection worker = config.GetSection("Worker");
int retries = worker.GetValue<int>("MaxRetries");
string? interval = worker["Interval"];

foreach (var child in config.GetSection("Endpoints").GetChildren())   // iterate sub-keys
    Console.WriteLine($"{child.Key} = {child["Url"]}");

bool exists = config.GetSection("Optional").Exists();
```

- `GetSection` **never returns null**. For a missing key it returns an empty section, and `Exists()` tells you whether anything is there.
- `GetChildren` enumerates the immediate sub-keys, which is useful for config-driven dictionaries and arrays.
- A missing key read through the indexer returns **null silently**. `GetValue<T>(key, default)` gives you a fallback.
- `GetRequiredSection("Worker")` throws `InvalidOperationException` if the section doesn't exist. Use it when a section is mandatory.

---

## Arrays and collections in configuration

The flat model represents arrays as **indexed keys**:

```json
{ "AllowedHosts": ["a.com", "b.com"], "Limits": [{ "Name": "x", "Max": 10 }] }
```

```
"AllowedHosts:0" = "a.com"
"AllowedHosts:1" = "b.com"
"Limits:0:Name"  = "x"
"Limits:0:Max"   = "10"
```

```csharp
var hosts = config.GetSection("AllowedHosts").Get<string[]>();   // bind to an array
```

Because arrays are just numbered keys (`:0`, `:1`), you can **override a single element** from another provider. For example, `AllowedHosts__0=override.com` replaces only the first entry.

Arrays **don't shrink** across layers. If the base file has 3 elements and the override has 2, element `:2` from the base file survives. If you need to replace a list wholesale, prefer a single delimited string or a dictionary keyed by name.

---

## Binding to typed objects

Rather than reading string keys everywhere, **bind** a section to a POCO. This is the foundation of the Options pattern ([11-Options.md](11-Options.md)):

```csharp
public class WorkerSettings
{
    public int MaxRetries { get; set; }
    public TimeSpan Interval { get; set; }
}

var settings = config.GetSection("Worker").Get<WorkerSettings>();   // creates and binds
config.GetSection("Worker").Bind(existingSettings);                 // binds into an existing instance
```

`Get<T>()`/`Bind()` map config keys onto a POCO's public properties **by name** (case-insensitive) and convert the strings to the property types through `TypeConverter`s. That covers `int`, `bool`, `TimeSpan`, `Uri`, enums, and more.

Useful binder options:

```csharp
var s = section.Get<WorkerSettings>(o =>
{
    o.ErrorOnUnknownConfiguration = true; // throw if config has keys the POCO lacks (catches typos)
    o.BindNonPublicProperties = false;    // default
});
```

**Source-generated binding (.NET 8+).** Reflection-based binding isn't trim- or AOT-safe. Setting `<EnableConfigurationBindingGenerator>true</EnableConfigurationBindingGenerator>` in the project makes the compiler generate the `Bind`/`Get`/`Configure<T>` code at build time. This is enabled automatically for projects that publish with Native AOT or trimming (see [Chapter 16](../16-InteropAOT/README.md)).

Binding is much better than scattering `config["Worker:MaxRetries"]`: it's typed, refactorable, and can be validated.

---

## Reload on change

File providers can watch for changes and reload without a restart:

```csharp
builder.Configuration.AddJsonFile("appsettings.json", optional: false, reloadOnChange: true);

// Low-level: react to changes through change tokens (IOptionsMonitor wraps this for you)
ChangeToken.OnChange(
    () => config.GetReloadToken(),
    () => Console.WriteLine("config reloaded"));
```

`reloadOnChange: true` re-reads the file when it changes on disk. The host's default `appsettings*.json` registrations already use it. You rarely consume `GetReloadToken()` directly: **`IOptionsMonitor<T>`** surfaces live-reloaded values to your services. Environment variables and command-line arguments are **read once at startup** and never reload. Details: [10-ConfigReload.md](10-ConfigReload.md).

---

## Secrets: never commit them

```bash
# User Secrets: LOCAL DEVELOPMENT only (stored in your user profile, not the repo)
dotnet user-secrets init
dotnet user-secrets set "ConnectionStrings:Default" "Server=localhost;..."
```

```csharp
// Production: pull secrets from a vault as just another configuration layer
builder.Configuration.AddAzureKeyVault(vaultUri, new DefaultAzureCredential());
```

The cardinal rule: **secrets don't belong in `appsettings.json`**, because it's committed to source control.
- **Local dev** → User Secrets.
- **Production** → environment variables injected by the orchestrator, or a secret store (Key Vault, AWS Secrets Manager, HashiCorp Vault) added as a configuration provider.

Full treatment: [13-Secrets.md](13-Secrets.md).

---

## Accessing configuration

Three ways, in order of preference:

```csharp
// 1. BEST: bind to typed Options and inject IOptions<T> (see 11-Options.md)
builder.Services.Configure<WorkerSettings>(builder.Configuration.GetSection("Worker"));
public class Worker(IOptions<WorkerSettings> options) { int n = options.Value.MaxRetries; }

// 2. Inject IConfiguration directly (fine for occasional reads)
public class Service(IConfiguration config) { string? x = config["Some:Key"]; }

// 3. At startup, read from builder.Configuration (the composition root)
var cs = builder.Configuration.GetConnectionString("Default");
```

Prefer the **Options pattern**. It's typed, validated and testable. Scattering `IConfiguration["string:keys"]` through your code is stringly-typed, unvalidated, and easy to mistype. Inject `IConfiguration` only where typed options don't fit.

---

## Common bugs

### Everything is a string

`config["Worker:MaxRetries"]` is the string `"5"`, not an int. Use `GetValue<int>` or bind to a typed object. Don't compare or calculate with the raw string.

### Wrong key separator in environment variables

JSON and code use `:`. Environment variables use `__` for hierarchy: `Worker__MaxRetries`, not `Worker:MaxRetries`.

### Missing key returns null silently

`config["Missing:Key"]` is `null`, with no error. Use `GetValue<T>(key, default)`, `Exists()`, `GetRequiredSection`, or validate bound options at startup ([12-OptionsValidation.md](12-OptionsValidation.md)).

### Binding fails silently for mismatched names

If a config key doesn't match any property name, binding just leaves the default value. Turn on `ErrorOnUnknownConfiguration` and validate options with `ValidateOnStart()` to catch misnamed values early.

### Secrets in `appsettings.json`

The file is committed, so the secret leaks into source control and its history. Use User Secrets in dev and environment variables or a vault in prod. Rotate anything that was ever committed.

### Expecting environment variables or arguments to reload

Only file-based providers reload (`reloadOnChange`). Environment variables and command-line arguments are read once, at startup.

### Precedence confusion

Later providers override earlier ones. If an override "isn't taking effect", check that it's registered **after** the source it should override. A custom `AddJsonFile` added after `AddEnvironmentVariables` will override the env vars. See [09-ConfigLayering.md](09-ConfigLayering.md).

### Arrays don't shrink across layers

Overriding a 3-element array with a 2-element one leaves the third element from the lower layer in place.

### Stringly-typed config everywhere

`config["A:B:C"]` scattered through code is fragile: typos compile, nothing is validated, and renames are invisible. Bind to typed Options.

---

## Performance notes

- Indexer reads walk the provider list in reverse until one has the key. That's cheap, but not free. Don't read configuration in hot loops. Bind once into options and keep the object.
- `IOptions<T>` binds **once** (it's a singleton). `IOptionsSnapshot<T>` rebinds **per scope** (per request), which can cost real time with large sections under high request rates.
- Reflection-based binding costs startup time. The configuration binding source generator removes the reflection and makes binding AOT-compatible.

## When to use / when to avoid

- **Use** typed Options for anything your services consume, `builder.Configuration` in the composition root, and `IConfiguration` for genuinely dynamic key lookups.
- **Avoid** injecting `IConfiguration` into domain or business classes, and avoid storing secrets in any committed file.

---

## Summary

- **`IConfiguration`** merges **layered** sources into one **flat string dictionary**: JSON → environment JSON → User Secrets → env vars → command line, with later sources winning.
- Nested JSON collapses to `:`-delimited string keys, and **every value is a string**. Environment variables use **`__`** as the separator. Keys are case-insensitive.
- Navigate with **`GetSection`/`GetChildren`/`Exists`**. Arrays are indexed keys (`:0`, `:1`) and don't shrink across layers.
- **Bind sections to typed POCOs** (`Get<T>`/`Bind`) as the basis of the Options pattern. Use the binding source generator for AOT and trimming.
- **`reloadOnChange`** reloads file providers, surfaced through `IOptionsMonitor`. Environment variables and arguments are read once.
- **Never commit secrets**: use User Secrets in dev and env vars or a vault in production.

→ Next: [08-ConfigProviders.md](08-ConfigProviders.md)
