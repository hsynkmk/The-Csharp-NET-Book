# Validating Options

## What it is

Configuration is *input*, and input can be wrong: a missing connection string, a negative timeout, a typo'd key that silently leaves a default, a URL that isn't a URL. **Options validation** checks options objects against rules (attributes, predicates, or validator classes). With **`ValidateOnStart()`** those checks run while the host boots, so a misconfigured app **refuses to start** and logs a message naming the bad setting.

```csharp
builder.Services.AddOptions<SmtpOptions>()
    .Bind(builder.Configuration.GetSection("Smtp"))
    .ValidateDataAnnotations()                                    // enforce [Required]/[Range]/...
    .Validate(o => o.Port is > 0 and < 65536, "Port must be 1–65535")
    .ValidateOnStart();                                           // run at startup, not on first use
```

## Why it exists

Without validation, a bad value sits quietly until the exact code path that reads it runs. That is often in production, under load, hours after the deploy.

```
Without ValidateOnStart:
  app starts "fine" → 3 hours later a request hits the SMTP path →
  cryptic NullReferenceException / FormatException → on-call paged → slow diagnosis.

With ValidateOnStart:
  app refuses to start → log: "SmtpOptions.Host: The Host field is required." →
  caught in CI / on deploy / immediately → fixed in minutes.
```

Startup validation shifts configuration errors **left**, from a random runtime failure to a deterministic startup failure with a precise message. In orchestrated environments (Kubernetes, App Service), a container that fails to start never passes its health checks, so the rollout halts **before** any traffic reaches the broken version. The rule is *fail fast*: a misconfigured app should never accept traffic.

---

## 1. DataAnnotations: declarative validation

Annotate the options class with validation attributes, then call `ValidateDataAnnotations()`:

```csharp
using System.ComponentModel.DataAnnotations;

public class SmtpOptions
{
    [Required] public string Host { get; set; } = "";
    [Range(1, 65535)] public int Port { get; set; }
    [Required, EmailAddress] public string FromAddress { get; set; } = "";
    [Range(typeof(TimeSpan), "00:00:01", "00:05:00")]
    public TimeSpan Timeout { get; set; }
    public bool UseSsl { get; set; }
}

builder.Services.AddOptions<SmtpOptions>()
    .Bind(builder.Configuration.GetSection("Smtp"))
    .ValidateDataAnnotations()
    .ValidateOnStart();
```

Common attributes include `[Required]`, `[Range]`, `[StringLength]`, `[MinLength]`/`[MaxLength]`, `[EmailAddress]`, `[Url]`, `[RegularExpression]`, `[Length]` (.NET 8+), `[AllowedValues]`/`[DeniedValues]` (.NET 8+), and `[Base64String]` (.NET 8+). The constraints are self-documenting because they sit on the type. `ValidateDataAnnotations()` validates **all properties** and reports every failing attribute, not just the first.

**Nested objects aren't validated automatically.** If `SmtpOptions` has a `Credentials` property, attributes on `Credentials` are ignored unless you mark the property with **`[ValidateObjectMembers]`**, or **`[ValidateEnumeratedItems]`** for collections. Both were added in .NET 8 and are honored by the source-generated validator below.

### Source-generated validation (.NET 8+, AOT-friendly)

`ValidateDataAnnotations()` uses reflection, so it isn't trim- or Native-AOT-safe. The **options validation source generator** produces the same checks at compile time:

```csharp
[OptionsValidator]
public partial class SmtpOptionsValidator : IValidateOptions<SmtpOptions> { }   // body is generated

builder.Services.AddOptions<SmtpOptions>()
    .Bind(builder.Configuration.GetSection("Smtp"))
    .ValidateOnStart();
builder.Services.AddSingleton<IValidateOptions<SmtpOptions>, SmtpOptionsValidator>();
```

Prefer this in trimmed/AOT apps (see [Chapter 16](../16-InteropAOT/README.md)) and anywhere you want validation with no reflection.

---

## 2. `Validate(predicate, message)`: inline rules

For rules attributes can't express, such as cross-field constraints or conditional rules:

```csharp
builder.Services.AddOptions<RetryOptions>()
    .Bind(config.GetSection("Retry"))
    .Validate(o => o.MaxAttempts >= 1, "MaxAttempts must be at least 1.")
    .Validate(o => o.BaseDelay < o.MaxDelay, "BaseDelay must be less than MaxDelay.")
    .ValidateOnStart();
```

Each `Validate` adds a check. The predicate runs against the **fully bound** options instance, so every property is populated. There are overloads that receive DI services: `.Validate<IHostEnvironment>((o, env) => env.IsDevelopment() || o.UseSsl, "SSL required outside Development")`.

---

## 3. `IValidateOptions<T>`: reusable, injectable validation

The most powerful mechanism is a class implementing `IValidateOptions<T>`. It can take **dependencies through DI**, report **several failures at once**, and handle **named options**:

```csharp
public sealed class SmtpOptionsPolicyValidator : IValidateOptions<SmtpOptions>
{
    public ValidateOptionsResult Validate(string? name, SmtpOptions o)
    {
        var failures = new List<string>();
        if (string.IsNullOrWhiteSpace(o.Host))
            failures.Add("Smtp:Host is required.");
        if (o.Port is < 1 or > 65535)
            failures.Add($"Smtp:Port {o.Port} is out of range (1–65535).");
        if (o.UseSsl && o.Port == 25)   // a team policy rule: implicit TLS goes on 465, STARTTLS on 587
            failures.Add("Smtp: with UseSsl, use port 465 or 587, not 25.");
        return failures.Count > 0 ? ValidateOptionsResult.Fail(failures) : ValidateOptionsResult.Success;
    }
}

builder.Services.AddSingleton<IValidateOptions<SmtpOptions>, SmtpOptionsPolicyValidator>();
```

The `name` parameter is the options name (`Options.DefaultName` = `""` for unnamed options), so one validator can apply different rules per named instance ([11-Options.md](11-Options.md)). Returning `ValidateOptionsResult.Skip` means "not applicable to this name". You can register several validators for the same `T`, and they all run.

---

## 4. FluentValidation (optional, for rich rules)

For complex validation with a fluent API, conditional rules (`.When`), collections and nested objects, **FluentValidation** is a popular library:

```csharp
public class SmtpOptionsFluentValidator : AbstractValidator<SmtpOptions>
{
    public SmtpOptionsFluentValidator()
    {
        RuleFor(x => x.Host).NotEmpty().WithMessage("SMTP host is required");
        RuleFor(x => x.Port).InclusiveBetween(1, 65535);
        RuleFor(x => x.FromAddress).NotEmpty().EmailAddress();
        RuleFor(x => x.Timeout).GreaterThan(TimeSpan.Zero).When(x => x.UseSsl);
    }
}
```

Bridge it into the options pipeline with a small generic `IValidateOptions<T>` adapter, so the host's fail-at-startup behavior is kept:

```csharp
public class FluentValidateOptions<T>(IServiceProvider sp) : IValidateOptions<T> where T : class
{
    public ValidateOptionsResult Validate(string? name, T options)
    {
        using var scope = sp.CreateScope();
        var validator = scope.ServiceProvider.GetRequiredService<IValidator<T>>();
        var result = validator.Validate(options);
        return result.IsValid
            ? ValidateOptionsResult.Success
            : ValidateOptionsResult.Fail(result.Errors.Select(e => $"{typeof(T).Name}.{e.PropertyName}: {e.ErrorMessage}"));
    }
}
```

Use the built-in mechanisms unless you already use FluentValidation elsewhere (it's also a common choice for request validation in [ASP.NET Core](../18-AspNetCore/08-Validation.md)) and want consistency.

---

## `ValidateOnStart()`: the critical piece

**By default, options validation runs lazily**: it runs when the options instance is first built, on first access to `.Value`. If a misconfigured option is only read on a rarely hit code path, the app starts "fine" and crashes later.

```csharp
builder.Services.AddOptions<SmtpOptions>()
    .Bind(config.GetSection("Smtp"))
    .ValidateDataAnnotations();          // ✗ validates LAZILY, on first .Value access

builder.Services.AddOptions<SmtpOptions>()
    .Bind(config.GetSection("Smtp"))
    .ValidateDataAnnotations()
    .ValidateOnStart();                  // ✓ validates at host start: bad config = boot failure
```

`ValidateOnStart()` registers the options type with a startup validator that the host runs **before** the hosted services start and before the server accepts requests. A failure throws `OptionsValidationException` out of `app.Run()`/`host.StartAsync()`. Its `Failures` list contains every message.

**Always add `ValidateOnStart()`** for options whose misconfiguration breaks the app.

### When does each accessor trigger validation?

| Accessor | Validation timing (without `ValidateOnStart`) |
|---|---|
| `IOptions<T>` | once, on first `.Value` |
| `IOptionsSnapshot<T>` | per scope, on first access in that scope |
| `IOptionsMonitor<T>` | when `CurrentValue`/`Get(name)` builds the value, and again after each reload |

On **reload** ([10-ConfigReload.md](10-ConfigReload.md)), `IOptionsMonitor` rebuilds and re-validates the value. A failure at that point **throws when the value is accessed**; it doesn't stop the running app or roll back to the last good value. So validation protects startup strongly. For hot-reloaded settings, handle a possible `OptionsValidationException` where you read `CurrentValue`, or don't make hot-reloadable settings safety-critical.

---

## Config validation vs guard clauses vs request validation

| Concern | Tool | Failure means |
|---|---|---|
| The **configuration** is valid | Options validation + `ValidateOnStart` (this file) | app doesn't start |
| **Method arguments** (programmer errors) | Guard clauses: `ArgumentNullException.ThrowIfNull`, `ArgumentOutOfRangeException.ThrowIfNegative` ([Defensive programming](../36-BestPractices/08-DefensiveProgramming.md)) | exception, i.e. a bug |
| **User input / request bodies** | Model validation in ASP.NET Core ([18-AspNetCore/08-Validation.md](../18-AspNetCore/08-Validation.md)) | 400 / ProblemDetails response |

These operate at different boundaries, so don't conflate them. And don't scatter `if (options.Host is null) throw …` through consuming services. Centralize the rules in the options validator so they run once, at startup, with a clear message.

---

## Common bugs

### Forgetting `ValidateOnStart()`

This is the most common mistake. Validation is configured, but it runs lazily, so bad config doesn't surface until the option is first read, often in production.

### Validating options that are never read

If nothing ever accesses `IOptions<T>.Value` and you didn't call `ValidateOnStart`, the lazy validation never runs. `ValidateOnStart` forces it either way.

### Attributes that never fire

`[Required]` and friends only run if you call `.ValidateDataAnnotations()` (or register a generated `[OptionsValidator]`). Attributes on their own do nothing.

### Nested objects silently unvalidated

Attributes on a nested options object are ignored without `[ValidateObjectMembers]` / `[ValidateEnumeratedItems]` on the parent property.

### Defaults masking missing config

A property with a default (`= 30`) never trips `[Required]`, and silently uses the default when the config is absent. Decide whether absence is an error (no default plus `[Required]`, or a validation rule) or acceptable (a sensible default).

### Expecting binding mismatches to throw

A config key that doesn't match a property name leaves the default and raises no error ([07-IConfiguration.md](07-IConfiguration.md)). Validation is what turns "silently defaulted" into a loud failure.

### Reload bypassing validation expectations

`IOptionsMonitor` re-validates on reload, but the failure throws on access, not at reload time. It won't stop the app and won't keep the previous good value.

### Over-validating non-critical options

Focus on values whose misconfiguration breaks the app: connection strings, endpoints, credentials, limits. Allow sensible defaults elsewhere.

---

## Performance notes

Validation runs when the options are built: once for `IOptions<T>`, once per scope for `IOptionsSnapshot<T>`, and per reload for `IOptionsMonitor<T>`. Keep validators cheap. **Never** do network or database calls inside a validator used with `IOptionsSnapshot<T>`, because it would run on every request. The source-generated validator avoids reflection entirely.

## When to use / when to avoid

- **Use** `ValidateOnStart()` with DataAnnotations or the source-generated validator for every options class the app can't run without. Use `IValidateOptions<T>` for cross-field rules or rules that need dependencies.
- **Avoid** validating user input with options validation (that's request validation), and avoid slow or external checks inside validators.

---

## Summary

- **Validate options** so misconfiguration becomes an immediate, clear **startup failure** (fail fast) instead of a latent runtime crash.
- There are three built-in mechanisms:
  - **`ValidateDataAnnotations()`**: declarative attributes, all properties checked. Nested objects need `[ValidateObjectMembers]`. Use **`[OptionsValidator]`** for source-generated, AOT-safe validation.
  - **`.Validate(predicate, msg)`**: cross-field rules.
  - **`IValidateOptions<T>`**: a DI service that can use dependencies, return several messages, and handle named options.
- **FluentValidation** can be bridged in through an `IValidateOptions<T>` adapter.
- **Always add `.ValidateOnStart()`**. Without it, validation is lazy (first `.Value`), so bad config surfaces in production instead of at boot.
- On **reload**, `IOptionsMonitor` re-validates but throws on access. Don't rely on it for hot-reloaded safety-critical settings.
- Keep **config validation** (startup), **argument guards** (bugs) and **request validation** (user input → 400) separate.

→ Next: [13-Secrets.md](13-Secrets.md)
