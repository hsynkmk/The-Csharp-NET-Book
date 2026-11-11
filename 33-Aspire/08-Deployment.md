# Deploying an Aspire App

## What it is

The AppHost ([02-AppHost.md](02-AppHost.md)) runs your distributed app locally, but the **same app model also drives deployment**. In current Aspire (13.x), deployment is a **pipeline**:

- **`aspire publish`** turns the app model into **artifacts** for a target: Docker Compose files, Helm charts, or Bicep for Azure.
- **`aspire deploy`** runs publish *and* the steps that apply those artifacts: building and pushing images, provisioning cloud resources, and rolling out.

Where it runs is decided in the AppHost by declaring a **compute environment**:

```csharp
var builder = DistributedApplication.CreateBuilder(args);

// Choose where compute resources are deployed (one or more environments)
var compose = builder.AddDockerComposeEnvironment("env");            // Docker Compose
// var aca  = builder.AddAzureContainerAppEnvironment("aca-env");    // Azure Container Apps

var cache = builder.AddRedis("cache");
var db    = builder.AddPostgres("pg").AddDatabase("orders");

builder.AddProject<Projects.Orders_Api>("api")
       .WithReference(db).WithReference(cache);

builder.Build().Run();
```

```bash
aspire publish                 # write artifacts (e.g. ./aspire-output/docker-compose.yaml, .env, Dockerfiles)
aspire deploy                  # publish + build images + apply (e.g. docker compose up -d)
aspire deploy --environment Staging
aspire destroy                 # tear the deployed environment down again
```

`publish` and `deploy` default to the **Production** environment, while `run` and `start` default to **Development**. Override with `--environment`.

## Why it exists

Multi-service apps usually drift: local docker-compose files, Kubernetes YAML, Bicep templates and CI scripts all describe *the same system* separately, and they disagree. Aspire's idea is a **single source of truth**, the C# app model, from which both the local environment and the deployment artifacts are generated. Adding a Redis reference to a service then updates local orchestration, connection-string injection, *and* the deployment output in one place.

---

## Targets

| Target | `publish` produces | `deploy` does |
|---|---|---|
| **Docker Compose** (`AddDockerComposeEnvironment`) | `docker-compose.yaml`, a `.env` file with parameters, Dockerfiles, in an `aspire-output` directory | builds images and runs `docker compose up -d --remove-orphans` |
| **Kubernetes** | **Helm charts** | runs `helm install` against the current `kubectl` context (requires Helm v4.2+) |
| **Azure Container Apps** (`AddAzureContainerAppEnvironment`) | **Bicep** for the environment and resources | provisions the Container Apps environment, a container registry and managed identity, then deploys the services |

Azure integrations map to **managed services** in production. `AddAzurePostgresFlexibleServer`, `AddAzureServiceBus`, `AddAzureStorage` and the like can still **run as local containers or emulators** in development (`RunAsContainer()` / `RunAsEmulator()`), while the deployment provisions the real service ([05-Integrations.md](05-Integrations.md)).

### What maps to what

| App model | Local (`aspire run`) | Deployed (e.g. Azure Container Apps) |
|---|---|---|
| `AddProject<T>` | a launched .NET process | a container image in the compute environment |
| `AddRedis` / `AddPostgres` | Docker containers | containers, or managed services with the Azure variants |
| `WithReference(...)` | connection strings and URLs injected as env vars | the same env vars, pointing at deployed endpoints |
| `AddParameter(name, secret: true)` | user secrets / AppHost config | a `.env` value, Container Apps secret, or Key Vault reference ([07-ConfigAndSecrets.md](07-ConfigAndSecrets.md)) |
| service discovery | local ports | platform DNS / ingress names ([04-ServiceDiscovery.md](04-ServiceDiscovery.md)) |

---

## The manifest and `azd`: the older path

Earlier Aspire versions (.NET Aspire 8/9) deployed by emitting a JSON **deployment manifest** (`--publisher manifest`), which the **Azure Developer CLI** (`azd init` / `azd up`) or community tools such as **Aspir8** consumed. **The manifest is now deprecated** in favor of the `publish`/`deploy` pipeline. Teams with existing `azd` workflows are still supported, so you'll meet `azd up` in many codebases, but new projects should use `aspire deploy` with a compute environment.

---

## CI/CD with Aspire

A typical pipeline ([34-Deployment/07-CICD.md](../34-Deployment/07-CICD.md)):
1. `dotnet test`, including Aspire integration tests ([09-TestingAspire.md](09-TestingAspire.md)).
2. `aspire publish --environment Production`. **Commit or archive the generated artifacts** (Compose, Helm, Bicep) so reviewers can see exactly what changes.
3. `aspire deploy`, or apply the artifacts with your existing tooling (Helm, `az deployment`, GitOps such as Argo CD/Flux).

Generating artifacts and deploying them with established tools is a common split. Aspire stays the source of truth while the platform team keeps its own rollout mechanisms.

---

## Common bugs

### Treating the dev setup as production-ready

`AddPostgres()` as a container is great locally, but in production you usually want a managed, backed-up database. Use the Azure (or other managed) integrations, or point at existing resources with `AddConnectionString` / `AsExisting(...)`.

### Secrets as plain parameters

A sensitive value without `secret: true` can be shown in the dashboard and written into generated artifacts. Mark secrets, and map them to the platform's secret store.

### Expecting Aspire to replace your platform

Aspire generates artifacts and drives provisioning, but your services run on real platforms (Container Apps, Kubernetes, Compose hosts) with their own operational concerns: scaling, networking, certificates, backups.

### Assuming the generated artifacts never change

Upgrading Aspire can change the generated output. Review the diffs of published artifacts on upgrades, as you would any infrastructure change.

### Hard-coding environment differences in services

Keep environment-specific values in AppHost parameters per environment, not in `if (env == "Production")` branches inside services.

---

## Performance notes

Deployed services pay no runtime cost for Aspire beyond what the service defaults add (OpenTelemetry, health checks, resilience; [03-ServiceDefaults.md](03-ServiceDefaults.md)). The AppHost **doesn't run in production**: it's a build- and deploy-time orchestrator.

## When to use / when to avoid

- **Use** `aspire deploy` for teams that want the app model to drive Compose, Helm or Azure Container Apps deployments, especially greenfield services.
- **Avoid** forcing it where a mature platform pipeline already exists. Use `aspire publish` to generate artifacts and feed them into that pipeline, or keep Aspire for local development only.

---

## Summary

- Aspire deploys through a pipeline: **`aspire publish`** generates artifacts (Compose, Helm charts, Bicep), and **`aspire deploy`** publishes and applies them. `aspire destroy` tears an environment down.
- The target is chosen in the AppHost with a **compute environment** (`AddDockerComposeEnvironment`, `AddAzureContainerAppEnvironment`, or a Kubernetes environment).
- The **JSON manifest is deprecated**. `azd`-based workflows remain supported, but new projects should use `aspire deploy`.
- Keep secrets as secret parameters, use managed services in production, and review the generated artifacts like any infrastructure code.

→ Next: [09-TestingAspire.md](09-TestingAspire.md)
