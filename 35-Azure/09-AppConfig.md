# Azure App Configuration

## What it is

**Azure App Configuration** is a managed service for **centralizing configuration** across multiple apps/services and managing **feature flags**. Instead of each service carrying its own `appsettings.json` (with duplicated/drifting values), shared settings live in one place, are updated without redeploying, and flow into apps via a **configuration provider** ([Ch17 §08](../17-HostingDIConfig/08-ConfigProviders.md)). It complements Key Vault ([07-KeyVault.md](07-KeyVault.md)) (which handles *secrets*) — App Config holds *non-secret* settings and feature flags, and can reference Key Vault for the secret bits. It's especially valuable for **multi-service** systems where consistent, dynamic configuration matters.

```csharp
builder.Configuration.AddAzureAppConfiguration(options => {
    options.Connect(new Uri("https://myconfig.azconfig.io"), new DefaultAzureCredential())   // keyless
           .Select("MyApp:*", labelFilter: builder.Environment.EnvironmentName)               // env-specific
           .ConfigureKeyVault(kv => kv.SetCredential(new DefaultAzureCredential()))           // resolve KV refs
           .UseFeatureFlags();                                                                 // feature flags
});
```

## Why it exists

With many services and environments, configuration spread across `appsettings.json` files and App Service settings drifts and is hard to audit, and changing a value means a redeploy. **Azure App Configuration** is a central store for settings and **feature flags**, with labels per environment, history, point-in-time snapshots, and **dynamic refresh** so running apps pick up changes without restarting.

---

## Why centralize configuration

For a single app, `appsettings.json` is fine ([Ch17](../17-HostingDIConfig/README.md)). But across **many services/instances**, problems appear:

- **Duplication/drift** — the same setting copied into many files diverges over time.
- **Redeploy to change config** — a setting change means rebuilding/redeploying each app.
- **No central view** — no single place to see/audit what's configured.

App Configuration solves these: settings live **centrally**, are **changed without redeploy** (apps refresh dynamically), are **versioned/audited**, and can be **labeled per environment** (dev/staging/prod) so one store serves all environments. Apps read them through the normal `IConfiguration` model — no app-specific code beyond adding the provider.

---

## Keys, labels, and environment separation

App Config stores **key-value** pairs, with **labels** to distinguish variants of the same key — the idiomatic way to separate environments:

```csharp
// Same key "MyApp:Timeout", different value per label (environment):
options.Select("MyApp:*", labelFilter: "Production");   // load only Production-labeled values
```

A key like `MyApp:Timeout` can have a `Development` label value and a `Production` label value; the app selects by its environment ([Ch17 §09](../17-HostingDIConfig/09-ConfigLayering.md)). This gives clean per-environment configuration from a single store, instead of separate files per environment.

---

## Dynamic refresh

A standout feature: apps can **refresh configuration at runtime** without restart, picking up central changes. You configure a **sentinel key** (a key whose change signals "config updated") and a refresh interval:

```csharp
options.ConfigureRefresh(refresh => refresh
    .Register("MyApp:Settings:Sentinel", refreshAll: true)   // watch a sentinel key
    .SetRefreshInterval(TimeSpan.FromSeconds(30)));
builder.Services.AddAzureAppConfiguration();   // middleware that triggers refresh
app.UseAzureAppConfiguration();
```

When you update the sentinel key in App Config, apps refresh their settings (read via `IOptionsMonitor<T>` for the live value — [Ch17 §11](../17-HostingDIConfig/11-Options.md)). This lets you **change behavior centrally and have it propagate** to running apps within the interval — powerful for tuning timeouts, toggling behavior, or coordinated config changes across a fleet.

---

## Feature flags / Feature Management

App Configuration integrates with **Feature Management** (`Microsoft.FeatureManagement`) — declarative **feature flags** that let you turn features on/off (or roll them out gradually) **without deploying code**:

```csharp
public class CheckoutController(IFeatureManager features) {
    public async Task<IActionResult> Index() {
        if (await features.IsEnabledAsync("NewCheckout"))   // flag controlled centrally
            return View("NewCheckout");
        return View("Checkout");
    }
}
```

```razor
@* In views: *@
<feature name="NewCheckout"><partial name="_NewCheckout" /></feature>
```

Feature flags support:
- **Simple on/off** toggles, changeable in App Config without redeploy.
- **Percentage rollouts** (enable for X% of users — gradual release).
- **Targeting** (specific users/groups) and time-windows.

This decouples **deployment** from **release** — ship code with a feature off, then enable it (for some/all users) via the flag, and roll back instantly by toggling it off. It's the foundation of progressive delivery / canary-style feature rollout (complementing deployment strategies — [Ch34 §07](../34-Deployment/07-CICD.md)).

---

## Connecting with refresh and feature flags

```csharp
builder.Configuration.AddAzureAppConfiguration(options =>
{
    options.Connect(new Uri(appConfigEndpoint), new DefaultAzureCredential())
           // unlabeled (shared) keys first, then environment-specific keys override them
           .Select(KeyFilter.Any, LabelFilter.Null)
           .Select(KeyFilter.Any, builder.Environment.EnvironmentName)
           // refresh everything when the sentinel key changes (checked at most every 30 s)
           .ConfigureRefresh(r => r.Register("Settings:Sentinel", refreshAll: true)
                                   .SetRefreshInterval(TimeSpan.FromSeconds(30)))
           // resolve Key Vault references stored in App Configuration
           .ConfigureKeyVault(kv => kv.SetCredential(new DefaultAzureCredential()))
           .UseFeatureFlags();
});
builder.Services.AddAzureAppConfiguration();
builder.Services.AddFeatureManagement();

var app = builder.Build();
app.UseAzureAppConfiguration();      // middleware that triggers refresh checks on requests
```

**The sentinel key pattern**: change all the settings you want, then bump `Settings:Sentinel`. Apps reload **everything at once**, so they never see a half-updated mix. Consumers read values through `IOptionsMonitor<T>`/`IOptionsSnapshot<T>` to see refreshed values ([17-HostingDIConfig/10-ConfigReload.md](../17-HostingDIConfig/10-ConfigReload.md)).

## Feature flags with filters

```csharp
public class CheckoutController(IFeatureManager features) : ControllerBase
{
    public async Task<IActionResult> Pay()
        => await features.IsEnabledAsync("NewCheckout") ? NewFlow() : OldFlow();
}
```

Built-in **feature filters** turn flags on conditionally:
- **Percentage**: gradual rollout,
- **TimeWindow**: on between two dates,
- **Targeting**: specific users or groups, plus a default rollout percentage.

**Variants** let one flag return different configurations, for A/B tests. See [36-BestPractices/22-FeatureFlags.md](../36-BestPractices/22-FeatureFlags.md).

## Snapshots and safety

**Snapshots** freeze a set of key-values at a point in time. Deploy an app pinned to a snapshot for reproducible releases and instant rollback. Store **secrets as Key Vault references**, never as plain values: App Configuration is for configuration, Key Vault for secrets.

---

## Common bugs
### Putting secrets in App Configuration

App Config is for **non-secret** settings; secrets belong in **Key Vault** ([07-KeyVault.md](07-KeyVault.md)). Store secrets in Key Vault and use **Key Vault references** from App Config (resolved via managed identity) — don't put raw secrets in App Config.

### Expecting refresh without a sentinel/middleware

Dynamic refresh requires configuring a **sentinel key** + refresh interval and the refresh middleware; without it, config is read once at startup. Set up `ConfigureRefresh` and `UseAzureAppConfiguration`.

### Reading refreshed values via `IOptions<T>`

`IOptions<T>` reads once and won't reflect a refresh. Use `IOptionsMonitor<T>` for values that change at runtime ([Ch17 §11](../17-HostingDIConfig/11-Options.md)).

### Confusing deployment with release

Feature flags let you **release** independently of **deploy** — but only if you wire flags into the code paths. Use `IFeatureManager`/`<feature>` tags so flags actually gate behavior.

### Connection strings over managed identity

Connect to App Config with **`DefaultAzureCredential` + RBAC**, not an access-key connection string ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)) — keyless, no secret to leak.

---

## Performance notes

Refresh doesn't poll on every request. The provider checks the sentinel at most once per refresh interval, and only when requests arrive (`UseAzureAppConfiguration`) or a refresher is triggered. Keep the interval reasonable (30 s or more), because App Configuration has request quotas per store tier.

## When to use / when to avoid

- **Use** App Configuration for shared settings across services and environments, for dynamic configuration, and for feature flags with gradual rollout.
- **Avoid** storing secrets in it (use Key Vault references), and avoid it for a single small app where `appsettings.json` plus App Service settings are enough.

---

## Summary

- **Azure App Configuration** centralizes **non-secret** configuration and **feature flags** across services — solving duplication/drift, enabling **change-without-redeploy**, central audit, and **per-environment labels** — flowing into apps via a **configuration provider** ([Ch17 §08](../17-HostingDIConfig/08-ConfigProviders.md)).
- It stores **key-value** pairs with **labels** (the idiomatic per-environment separation) and supports **dynamic refresh** (sentinel key + interval + middleware) so running apps pick up central changes via **`IOptionsMonitor<T>`** without restart.
- **Feature Management** provides declarative **feature flags** (on/off, **percentage rollout**, targeting) that **decouple deployment from release** — ship code with a feature off, enable it centrally, roll back by toggling.
- Use it **with Key Vault** (App Config for settings/flags, **Key Vault for secrets** via references — [07-KeyVault.md](07-KeyVault.md)); connect with **managed identity** ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)).

→ Next: [10-AppInsights.md](10-AppInsights.md)
