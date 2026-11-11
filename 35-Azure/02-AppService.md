# Azure App Service

## What it is

**Azure App Service** is a fully managed Platform-as-a-Service (PaaS) for hosting web apps and APIs. You deploy your ASP.NET Core app, and Azure runs the OS, patches the .NET runtime, load-balances, scales, and terminates TLS. There are no VMs or clusters to manage.

It's the **lowest-friction** way to run a .NET web app in Azure:
- no Dockerfile is required (containers are supported too),
- CI/CD is built in,
- **deployment slots** give zero-downtime releases, and
- configuration, secrets, identity and monitoring integrate tightly.

This file covers both deployment mechanics and the **Azure integration** view: how an App Service app authenticates to *other* Azure services, which is keyless with managed identity ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)).

## Why it exists

Running a web app yourself means owning the OS image, runtime patches, a reverse proxy, certificates, load balancing, autoscaling, log collection and blue/green deployments. App Service packages all of that into a managed service, so a small team can ship and operate a production web app without platform engineers. The trade-off is less control than containers on Kubernetes ([34-Deployment/04-Kubernetes.md](../34-Deployment/04-Kubernetes.md)).

---

## Plans, tiers and OS

An **App Service Plan** is the set of VMs your apps run on. Its tier determines the features:

| Tier | Typical use | Notable features |
|---|---|---|
| Free / Shared | experiments | shared infrastructure, no custom TLS / scale-out |
| Basic | dev/test, small apps | dedicated VMs, manual scale |
| Standard | production | **autoscale**, **deployment slots**, backups |
| Premium (v3/v4) | production at scale | faster hardware, more slots/instances, VNet integration |
| Isolated (ASE) | compliance / network isolation | single-tenant environment |

Several apps can share one plan, and therefore its CPU and memory. You choose **Linux** or **Windows** per plan. Linux is the common choice for new ASP.NET Core apps and container deployments. Windows is needed for some legacy dependencies (and gives IIS-style features such as `applicationInitialization`).

---

## Deploying to App Service

There are several deployment paths, from simplest to most controlled:

```bash
# 1. Zip deploy from a published folder (framework-dependent; App Service provides the runtime)
dotnet publish -c Release -o ./publish
cd publish && zip -r ../app.zip . && cd ..
az webapp deploy --resource-group rg --name myapp --src-path app.zip --type zip

# 2. Run your own container image
az webapp create --resource-group rg --plan myplan --name myapp \
    --container-image-name myregistry.azurecr.io/myapp:1.2.0
```

- **Zip/folder deploy**: publish and upload. App Service runs the app on its managed .NET runtime ([34-Deployment/01-PublishModes.md](../34-Deployment/01-PublishModes.md)). New .NET versions usually appear shortly after GA. Self-contained deployment also works if you need a runtime version the platform doesn't have yet.
- **Container deploy**: run your own image ([34-Deployment/02-Docker.md](../34-Deployment/02-Docker.md)) for custom native dependencies or full control. Pull from Azure Container Registry with a managed identity.
- **CI/CD**: GitHub Actions or Azure Pipelines deploy on push ([34-Deployment/07-CICD.md](../34-Deployment/07-CICD.md)). The portal's Deployment Center can generate the workflow for you.

---

## Configuration flow

App Service supplies configuration as **environment variables**, which .NET reads through the standard configuration providers ([17-HostingDIConfig/08-ConfigProviders.md](../17-HostingDIConfig/08-ConfigProviders.md)). You don't need any App Service-specific code:

```
App Setting  "Worker__MaxRetries" = "10"                 → config key "Worker:MaxRetries"
App Setting  "ConnectionStrings__Db" = "Server=..."       → config key "ConnectionStrings:Db"
Key Vault reference: "Smtp__Password" = "@Microsoft.KeyVault(SecretUri=https://kv.vault.azure.net/secrets/smtp-pw/)"
```

- **App Settings** become environment variables, use `__` for nested keys, and override `appsettings.json` because environment variables are a later layer ([17-HostingDIConfig/09-ConfigLayering.md](../17-HostingDIConfig/09-ConfigLayering.md)).
- **Connection Strings** have their own section in the portal. They're exposed as prefixed environment variables, such as `SQLAZURECONNSTR_Db` and `CUSTOMCONNSTR_Db`, which the environment-variable provider maps to `ConnectionStrings:Db`.
- **Key Vault references**: App Service resolves a setting written as `@Microsoft.KeyVault(...)` from Key Vault, **using the app's managed identity**. The secret lives only in the vault ([07-KeyVault.md](07-KeyVault.md)).
- **Azure App Configuration** ([09-AppConfig.md](09-AppConfig.md)) provides centralized configuration and feature flags shared by many apps.

The rule of thumb: App Settings for non-secrets, Key Vault references (through managed identity) for secrets. That keeps secrets out of both the repo and the App Service configuration blade.

---

## Managed identity: keyless access to other Azure services

Turn on a **managed identity** (system- or user-assigned) for the app. Your code then authenticates to other Azure services **without any credentials in configuration**, because `DefaultAzureCredential` picks up the App Service identity automatically:

```csharp
// In production this resolves to the App Service managed identity;
// locally it falls back to your Visual Studio / Azure CLI login.
builder.Services.AddAzureClients(c =>
{
    c.AddBlobServiceClient(new Uri("https://acct.blob.core.windows.net"));
    c.AddServiceBusClientWithNamespace("ns.servicebus.windows.net");
    c.UseCredential(new DefaultAzureCredential());
});
```

Then grant the identity **RBAC roles** on each target resource:
- *Storage Blob Data Contributor* on the storage account,
- *Azure Service Bus Data Sender* on the namespace,
- *Key Vault Secrets User* on the vault.

There are no connection strings or keys to leak or rotate. The app proves its identity through Microsoft Entra ID.

---

## Deployment slots: zero-downtime releases

**Deployment slots** (Standard tier and above) are separate, live copies of your app, such as `staging` next to `production`. You deploy to a slot and then **swap**:

```bash
az webapp deployment slot create --name myapp --resource-group rg --slot staging
# deploy the new version to 'staging', verify it, then:
az webapp deployment slot swap --name myapp --resource-group rg --slot staging --target-slot production
```

- The swap **warms up** the staging instances before switching traffic, so users don't hit a cold start. You can point the warm-up at your health endpoint with the `WEBSITE_SWAP_WARMUP_PING_PATH` app setting (and `WEBSITE_SWAP_WARMUP_PING_STATUSES` for accepted status codes).
- **Rollback is just swapping back**, and it's immediate.
- Settings are either **swapped** with the code or **slot-specific** ("deployment slot setting"). Keep environment-specific values, such as a staging database, sticky to the slot.
- **Auto-swap** can promote a slot automatically after each successful deployment.
- You can route a percentage of production traffic to a slot for **testing in production**.

Slots give you blue/green deployments and instant rollback **without** Kubernetes, and they're a major reason teams pick App Service.

---

## Scaling

- **Scale up** (vertical): move to a bigger plan with more CPU and memory per instance.
- **Scale out** (horizontal): add instances, manually or with **autoscale** rules (CPU, memory, HTTP queue length, a schedule, or custom metrics). App Service load-balances across them.
- **Stateless requirement**: scaled-out instances are interchangeable, so keep state out of process, in a distributed cache or database ([20-DataAndCaching](../20-DataAndCaching/README.md)). **ARR affinity** (sticky sessions) is on by default for compatibility. Turn it off for stateless apps so load spreads evenly.
- Turn on **Always On** for apps with background work or strict latency requirements. Otherwise idle apps are unloaded, and the next request pays the startup cost.

---

## Observability and health

- **Application Insights** ([10-AppInsights.md](10-AppInsights.md)): your OpenTelemetry / `ILogger` telemetry ([26-Observability](../26-Observability/README.md)) flows to a managed APM with traces, metrics, live metrics and failures.
- **Health check path**: point App Service at your `/health` endpoint ([26-Observability/10-HealthChecks.md](../26-Observability/10-HealthChecks.md)). Instances that keep failing are taken out of load-balancer rotation and eventually replaced.
- **Log streaming and diagnostic settings** give live logs and archive them to Log Analytics or Storage without SSHing into a box. The **Diagnose and solve problems** blade can collect memory dumps and profiler traces from the running app.

---

## Where App Service fits in the Azure picture

App Service is one of several Azure compute options. Choose by the shape of the app ([34-Deployment](../34-Deployment/README.md), [33-Aspire/08-Deployment.md](../33-Aspire/08-Deployment.md)):

| Option | Best for |
|---|---|
| **App Service** | a single web app or API: the simplest managed hosting, with slots and autoscale |
| **Azure Functions** | event-driven / serverless, pay per execution ([03-Functions.md](03-Functions.md)) |
| **Azure Container Apps** | containerized microservices, scale to zero; the default target for Aspire |
| **AKS** (Kubernetes) | full control, complex orchestration ([34-Deployment/04-Kubernetes.md](../34-Deployment/04-Kubernetes.md)) |

App Service is the pragmatic choice for a straightforward web app. Multi-service systems lean toward Container Apps or AKS, often through Aspire ([33-Aspire](../33-Aspire/README.md)).

---

## Common bugs

### Secrets in App Settings as plaintext

Better than the repo, but the secret is still visible in the portal and in ARM exports. Use **Key Vault references + managed identity** so the secret lives only in the vault.

### Managed identity without RBAC roles

Enabling the identity isn't enough. Without a role assignment on the target resource, calls fail with `403`. Also, role assignments can take a few minutes to propagate.

### Wrong nested-config separator

App Settings must use `__` for nested keys (`ConnectionStrings__Db`). A literal `:` isn't accepted on Linux App Service, so the key never binds.

### Swapping without warm-up or health checks

If the app's startup is slow and there's no warm-up path, traffic can reach a not-yet-ready instance. Configure the warm-up ping path, make readiness reflect real dependencies, and verify the staging slot before you swap.

### Slot-specific settings that swap

A staging connection string that isn't marked as a "deployment slot setting" moves to production during the swap. Mark environment-specific settings as sticky.

### Stateful app + scale-out

In-memory session or cache state breaks as soon as there's a second instance, or after a restart. Externalize the state, and don't depend on ARR affinity for correctness.

### Choosing App Service for a multi-service system

A dozen services with their own orchestration needs fit Container Apps or Kubernetes (often through Aspire) better than a dozen App Service apps.

---

## Summary

- **App Service** is managed PaaS for web apps and APIs. Azure handles the OS, runtime patching, load balancing, scaling and TLS. Deploy by **zip**, **container** or **CI/CD**; standard apps need no Dockerfile.
- **Configuration** arrives as environment variables from App Settings (`__` for nested keys; they override `appsettings.json`). Secrets come in through **Key Vault references** resolved with the app's **managed identity**.
- **Managed identity + RBAC** gives keyless access to Storage, Service Bus, Key Vault, Cosmos DB and other services through `DefaultAzureCredential`.
- **Deployment slots** provide zero-downtime blue/green releases: deploy to staging, warm up, **swap**, and swap back to roll back. Keep environment-specific settings sticky to their slot.
- **Scale up or out** with autoscale, but only for **stateless** apps. Turn off ARR affinity and use Always On where appropriate. Wire up **Application Insights** and a **health check path**.
- Pick App Service for a single web app. Use **Container Apps / AKS** (often through Aspire) for multi-service systems.

→ Next: [03-Functions.md](03-Functions.md)
