# Feature Flags

## What it is

A **feature flag** (feature toggle) is a switch that turns a piece of functionality on or off **at runtime, without deploying code**. Its central value is **decoupling deployment from release**: you can ship code with a feature **off**, deploy it safely (it's dormant), then **enable** it later — for everyone, a percentage of users, or specific groups — and **roll it back instantly** by flipping the switch (no redeploy). This enables progressive/canary rollouts ([Ch34 §07](../34-Deployment/07-CICD.md)), A/B testing, kill-switches for risky features, and trunk-based development (merge incomplete features behind a flag). In .NET, the **`Microsoft.FeatureManagement`** library provides this, and it integrates with **Azure App Configuration** ([Ch35 §09](../35-Azure/09-AppConfig.md)) for centralized control.

```csharp
builder.Services.AddFeatureManagement();   // reads flags from configuration ([Ch13])

public class CheckoutController(IFeatureManager features) {
    public async Task<IActionResult> Index() =>
        await features.IsEnabledAsync("NewCheckout") ? View("NewCheckout") : View("Checkout");
}
```

```razor
@* In Razor views: *@
<feature name="NewCheckout"><partial name="_NewCheckout" /></feature>
```

## Why it exists

Big-bang releases bundle deployment risk with business risk: code reaches production and users at the same moment, so any problem means a rollback. **Feature flags** separate the two. Code ships dark, then turns on for internal users, a percentage of customers, or a specific tenant, and turns off instantly if something goes wrong, with no redeploy. They also enable trunk-based development, because unfinished work can merge behind a flag.

---

## Why flags matter

- **Deploy ≠ release** — ship code dark, enable when ready. Deployment becomes low-risk (the code is inert until flagged on); release becomes a config change, not a deploy.
- **Instant rollback** — a misbehaving feature is disabled by flipping the flag, far faster and safer than rolling back a deployment.
- **Progressive rollout** — enable for 5% → 25% → 100%, watching telemetry ([Ch26](../26-Observability/README.md)) at each step to catch problems with limited blast radius (canary — [Ch34 §07](../34-Deployment/07-CICD.md)).
- **Targeting / A-B testing** — enable for specific users/segments to test or gradually onboard.
- **Trunk-based development** — merge incomplete work behind an off flag instead of long-lived branches.

This is why feature flags are a cornerstone of modern continuous delivery.

---

## Feature filters

`Microsoft.FeatureManagement` supports **feature filters** — flags enabled conditionally, not just on/off:

- **Percentage filter** — enable for X% of requests/users (gradual rollout).
- **Targeting filter** — enable for named users/groups, with percentage rollout per group (e.g., "all internal users + 10% of everyone else").
- **Time window filter** — enable between dates (scheduled releases, promotions).
- **Custom filters** — your own logic (per tenant — [21-MultiTenancy.md](21-MultiTenancy.md), per region, etc.).

```json
{ "FeatureManagement": {
    "NewCheckout": {
      "EnabledFor": [
        { "Name": "Percentage", "Parameters": { "Value": 25 } }
      ] } } }
```

Filters turn a binary toggle into a **controlled rollout mechanism** — the same flag drives "off → 25% → everyone" by changing configuration.

---

## Where flags live

Flags are read via the standard configuration system ([Ch17](../17-HostingDIConfig/README.md)), so their **source** can be:

- **`appsettings.json`** — simple, but changing a flag means a redeploy/restart (loses the "change without deploy" benefit). Fine for static toggles.
- **Azure App Configuration** ([Ch35 §09](../35-Azure/09-AppConfig.md)) — **centralized, dynamic**: change a flag in the portal and running apps pick it up (via refresh — [Ch17 §10](../17-HostingDIConfig/10-ConfigReload.md)) **without redeploy** — the full benefit. The recommended backing for real feature management.
- A database or third-party flag service (LaunchDarkly, etc.) for advanced targeting/auditing.

For the decouple-deploy-from-release benefit, the flag source must be **changeable at runtime** (App Config or a flag service) — a flag baked into `appsettings.json` only toggles on redeploy.

---

## Operational discipline

Flags add power but also **debt** if unmanaged:

- **Remove stale flags** — a fully-rolled-out feature's flag is dead weight (and a source of confusion/bugs from the now-unused off path). Treat flag removal as part of finishing a feature.
- **Avoid flag explosion / interaction** — many interacting flags create a combinatorial test matrix; keep flags few and short-lived where possible.
- **Test both paths** — code behind a flag means *both* on and off states must work and be tested ([Ch31](../31-Testing/README.md)) until the flag is removed.
- **Audit/permissions** — flag changes alter production behavior; control who can change them and log changes (App Config / a flag service provides this).

Flags are a means to safer delivery, not permanent forks — the discipline is to **roll out, then clean up**.

---

## Microsoft.FeatureManagement in ASP.NET Core

```json
// appsettings.json (or Azure App Configuration)
{
  "feature_management": {
    "feature_flags": [
      { "id": "NewCheckout", "enabled": true,
        "conditions": { "client_filters": [
          { "name": "Microsoft.Targeting",
            "parameters": { "Audience": { "Users": ["qa@contoso.com"], "Groups": [ { "Name": "beta", "RolloutPercentage": 100 } ], "DefaultRolloutPercentage": 10 } } } ] } }
    ]
  }
}
```

```csharp
builder.Services.AddFeatureManagement()
                .WithTargeting();                                    // targeting context from the current user

// In code
public sealed class CheckoutHandler(IFeatureManager features)
{
    public async Task<Result> Handle(Cart cart) =>
        await features.IsEnabledAsync("NewCheckout") ? await NewFlow(cart) : await LegacyFlow(cart);
}

// On MVC controllers / actions
[FeatureGate("NewCheckout")]
public IActionResult Beta() => View();
```

**Variants** (`IVariantFeatureManager.GetVariantAsync("Checkout")`) return a named configuration per user, for A/B tests and gradual configuration changes. With Azure App Configuration, flags change at runtime without a deploy ([35-Azure/09-AppConfig.md](../35-Azure/09-AppConfig.md)).

## Kinds of flags (and their lifetimes)

| Kind | Lifetime | Example |
|---|---|---|
| **Release toggle** | days to weeks, then **delete** | hide an unfinished feature |
| **Experiment** | weeks | A/B test a new checkout |
| **Ops toggle / kill switch** | long-lived | disable an expensive recommendation call under load |
| **Permission / entitlement** | long-lived (often better modelled as authorization) | premium-only feature |

Track every flag's **owner and expiry**. Stale release toggles are technical debt: every flag doubles the code paths to test.

---

## Common bugs
### Flags in `appsettings.json` for dynamic control

A flag baked into deployed config only changes on redeploy — losing the "release without deploy" benefit. Use **App Configuration** (or a flag service) for runtime-changeable flags ([Ch35 §09](../35-Azure/09-AppConfig.md)).

### Stale flags never removed

Long-lived flags accumulate, complicating code and testing and risking bugs from unused branches. Remove a flag once its feature is fully rolled out — finish the cleanup.

### Not testing the off path

Code behind a flag has two states; testing only the on path means the off (or rollback) path may be broken. Test both until the flag is gone.

### Flag explosion / interactions

Many interacting flags create an unmanageable test/behavior matrix. Keep flags few, focused, and short-lived; avoid deep nesting of flag conditions.

### No control/audit over flag changes

A flag change alters production behavior instantly — without access control/auditing, that's risky. Restrict who can toggle flags and log changes.

---

## Performance notes

Flag evaluation is in-memory and cheap, but it shouldn't sit inside tight loops calling remote providers. Evaluate once per request, or cache the result in a scoped service. With remote providers, rely on the SDK's cache and refresh intervals.

## When to use / when to avoid

- **Use** flags for gradual rollouts, kill switches, experiments, and merging unfinished work.
- **Avoid** using them as permanent configuration or authorization, and avoid nesting flags inside flags. Remove release toggles as soon as the rollout is complete.

---

## Summary

- A **feature flag** turns functionality on/off **at runtime without deploying** — its core value is **decoupling deployment from release**: ship code dark, enable when ready (for all / a %/ specific groups), and **roll back instantly** by flipping the switch.
- In .NET, **`Microsoft.FeatureManagement`** (`IFeatureManager` / `<feature>` tags) reads flags from configuration; **feature filters** (percentage, targeting, time window, custom) turn a toggle into a **controlled rollout** (canary, A/B, scheduled).
- For the full benefit the flag source must be **runtime-changeable** — **Azure App Configuration** ([Ch35 §09](../35-Azure/09-AppConfig.md)) gives centralized, dynamic flags picked up without redeploy; flags in `appsettings.json` only change on deploy.
- Apply **operational discipline**: **remove stale flags**, avoid flag explosion, **test both on/off paths**, and **control/audit** flag changes — flags enable safer continuous delivery ([Ch34 §07](../34-Deployment/07-CICD.md)), not permanent forks.

→ Next: [23-Versioning.md](23-Versioning.md)
