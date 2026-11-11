# CI/CD

## What it is

**CI/CD** automates the path from a commit to a deployed app. **Continuous Integration (CI)** builds and tests every change so problems surface immediately; **Continuous Delivery/Deployment (CD)** takes a passing build and packages/ships it (to a registry, then to an environment). For .NET, the pipeline is a sequence of `dotnet` commands plus container build/push and a deploy step — expressed in **GitHub Actions**, **Azure Pipelines**, GitLab CI, etc. The shape is the same everywhere: **restore → build → test → publish/containerize → push → deploy**, with quality gates that stop a bad change before it ships.

```yaml
# GitHub Actions — build, test, and containerize a .NET app
name: ci
on: { push: { branches: [main] }, pull_request: {} }
jobs:
  build-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-dotnet@v4
        with: { dotnet-version: '10.0.x' }
      - run: dotnet restore
      - run: dotnet build -c Release --no-restore
      - run: dotnet test -c Release --no-build --logger trx --collect:"XPlat Code Coverage"
```

## Why it exists

Manual builds and deployments are slow, inconsistent and risky: someone forgets a step, deploys from a dirty working copy, or skips the tests. **CI/CD** automates the path from commit to production. Every change is built, tested and scanned the same way, and deployments become frequent, small and reversible, which is the strongest predictor of both delivery speed and stability.

---

## The canonical .NET pipeline

| Stage | Command / action | Purpose |
|---|---|---|
| **Restore** | `dotnet restore` | fetch NuGet packages (cache for speed) |
| **Build** | `dotnet build -c Release --no-restore` | compile; fail on errors/warnings-as-errors |
| **Test** | `dotnet test --no-build` | run unit/integration tests ([Ch31](../31-Testing/README.md)); fail on red |
| **Publish** | `dotnet publish -c Release` | produce the deployable artifact ([01-PublishModes.md](01-PublishModes.md)) |
| **Containerize** | `docker build`/`/t:PublishContainer` | build the image ([02-Docker.md](02-Docker.md)) |
| **Push** | `docker push` | publish the image to a registry, tagged with the version |
| **Deploy** | `helm upgrade`/`azd deploy`/`kubectl` | roll out to an environment ([04](04-Kubernetes.md), [05](05-Helm.md)) |

Each stage is a **gate**: build failures, test failures, or (optionally) coverage/security thresholds stop the pipeline before a broken change advances. This is the value of CI — fast, automatic feedback on every commit/PR.

---

## CI: build and test on every change

The CI half runs on every push/PR and is about **catching problems early**:

- **Build with warnings-as-errors** (where practical) so quality issues fail the build.
- **Run the test suite** — unit tests always; integration tests (`WebApplicationFactory`/Testcontainers — [Ch31 §05–06](../31-Testing/05-IntegrationTesting.md)) where the runner has Docker. Publish test results and **coverage** ([Ch31 §07](../31-Testing/07-TestStrategy.md)).
- **Static analysis / security**: run analyzers, `dotnet format --verify-no-changes`, and dependency/vulnerability scans (e.g., `dotnet list package --vulnerable`).
- **Cache** NuGet packages and build outputs to keep the pipeline fast.

A green CI run means the change compiles, passes tests, and meets quality gates — the precondition for shipping.

---

## CD: package and deploy

The CD half takes a passing build and ships it:

- **Build & tag the container image** with the commit SHA or a semantic version (never just `latest` — pin for reproducibility/rollback — [05-Helm.md](05-Helm.md)).
- **Push** to a registry (ACR, Docker Hub, GHCR).
- **Deploy** to the target: `helm upgrade --install` to Kubernetes, `azd deploy` for Aspire/Azure ([Ch33 §08](../33-Aspire/08-Deployment.md)), `kubectl apply`, or App Service deploy ([02-AppService.md](../35-Azure/02-AppService.md)).
- **Environments & approvals**: deploy to staging automatically, gate production behind a manual approval (Continuous *Delivery*) or deploy straight through (Continuous *Deployment*).

```yaml
  deploy:
    needs: build-test
    runs-on: ubuntu-latest
    steps:
      - run: |
          docker build -t myregistry.azurecr.io/orderapi:${{ github.sha }} .
          docker push  myregistry.azurecr.io/orderapi:${{ github.sha }}
      - run: helm upgrade --install orderapi ./chart --set image.tag=${{ github.sha }} -f values.prod.yaml
```

---

## Deployment strategies

How the new version replaces the old (often handled by the platform — [04-Kubernetes.md](04-Kubernetes.md)):

- **Rolling update** — gradually replace old Pods with new (default in K8s; zero-downtime, gated by readiness probes).
- **Blue/green** — run the new version alongside the old, switch traffic at once, roll back instantly by switching back.
- **Canary** — route a small % of traffic to the new version, watch metrics ([Ch26](../26-Observability/README.md)), then ramp up — catches regressions with limited blast radius.

The safer strategies (blue/green, canary) rely on good **observability** to decide whether to proceed or roll back — wiring CD to your telemetry closes the loop.

---

## Secrets and supply-chain in pipelines

- **Secrets**: store registry creds, cloud credentials, and deploy secrets in the CI system's **secret store** (GitHub Actions secrets, Azure Pipelines variable groups / Key Vault) — never in the repo ([Ch17 §13](../17-HostingDIConfig/13-Secrets.md)). Prefer **OIDC/federated** credentials over long-lived secrets where supported.
- **Supply chain**: scan dependencies for vulnerabilities, generate an **SBOM**, and ideally **sign** images/artifacts so deployments verify provenance.
- **Least privilege**: the pipeline's deploy identity should have only the permissions it needs.

---

## A complete GitHub Actions pipeline

```yaml
name: ci
on: { push: { branches: [main] }, pull_request: {} }
permissions: { contents: read, id-token: write }          # id-token for OIDC to the cloud: no stored secrets

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-dotnet@v4
        with: { global-json-file: global.json, cache: true, cache-dependency-path: '**/packages.lock.json' }
      - run: dotnet restore --locked-mode                 # fail if dependencies drift from the lock file
      - run: dotnet build -c Release --no-restore -p:ContinuousIntegrationBuild=true
      - run: dotnet test -c Release --no-build --collect:"XPlat Code Coverage" --logger trx
      - run: dotnet list package --vulnerable --include-transitive   # or rely on NuGetAudit warnings-as-errors
      - run: dotnet publish src/Shop.Api -c Release /t:PublishContainer -p:ContainerImageTag=${{ github.sha }}

  deploy:
    needs: build
    if: github.ref == 'refs/heads/main'
    environment: production                               # required reviewers / protection rules
    runs-on: ubuntu-latest
    steps:
      - uses: azure/login@v2                              # federated (OIDC) login: no client secret stored
        with: { client-id: '${{ vars.AZURE_CLIENT_ID }}', tenant-id: '${{ vars.AZURE_TENANT_ID }}', subscription-id: '${{ vars.AZURE_SUBSCRIPTION_ID }}' }
      - run: az containerapp update -n shop-api -g shop --image myregistry.azurecr.io/shop-api:${{ github.sha }}
```

Equivalent steps exist in Azure Pipelines and GitLab CI. The principles are what matter:
- **build once, deploy the same artifact everywhere**,
- **pin the SDK** with `global.json`,
- **lock dependencies**,
- **test before publishing**,
- **use OIDC federation instead of stored cloud credentials**.

## Supply-chain hygiene

- **Deterministic, traceable builds**: `ContinuousIntegrationBuild=true`, plus **SourceLink** (on by default for SDK projects on GitHub/Azure DevOps), so binaries map to exact commits.
- **SBOM** generation (for example the `Microsoft.Sbom` tool or `dotnet publish` integrations) records what shipped.
- **NuGet**: package source mapping, lock files, `NuGetAudit`, and (.NET 11 SDK) a minimum package age ([30-BuildTooling/03-NuGet.md](../30-BuildTooling/03-NuGet.md)).
- **Sign** packages and binaries, scan container images, and pin actions to versions or SHAs.

---

## Common bugs
### `latest` image tags

Deploying `:latest` makes releases non-reproducible and breaks rollback. Tag with the **commit SHA / semantic version** and deploy that specific tag ([05-Helm.md](05-Helm.md)).

### Tests that need Docker on a runner without it

Integration tests using Testcontainers ([Ch31 §08](../31-Testing/08-TestContainers.md)) need Docker on the runner. Ensure the runner supports it, or gate those tests to a stage that does.

### Secrets in pipeline files

Hardcoding credentials in YAML leaks them. Use the CI secret store / OIDC federation; never commit secrets.

### No quality gates

A pipeline that builds and ships without failing on test/security issues defeats CI's purpose. Make failures **stop** the pipeline (tests, analyzers, vulnerability scans).

### Slow pipelines from no caching

Re-restoring NuGet and rebuilding everything each run is slow. Cache packages/build outputs and use `--no-restore`/`--no-build` between stages.

---

## Performance notes

Cache NuGet packages (keyed on lock files) and Docker layers. Split slow integration tests (Testcontainers, Aspire) into a parallel job. Run the fast unit suite first and fail early. A 10-minute pipeline gets run; a 60-minute pipeline gets bypassed.

## When to use / when to avoid

- **Use** CI on every pull request and CD with automated promotion (dev → staging → production) behind approvals for production, with blue/green or canary releases where risk is high.
- **Avoid** deploying from developer machines, sharing long-lived cloud secrets with CI, and pipelines that rebuild per environment (build once, promote the artifact).

---

## Summary

- **CI/CD** automates **restore → build → test → publish/containerize → push → deploy** — CI builds/tests every change for fast feedback; CD packages a passing build and ships it (registry → environment), expressed in GitHub Actions/Azure Pipelines/etc.
- **CI** runs on every push/PR with **quality gates** (warnings-as-errors, the test suite incl. integration tests where Docker is available, coverage, analyzers, vulnerability scans) — a green run is the precondition to ship; **cache** for speed.
- **CD** builds and **version/SHA-tags** the image (never `latest`), pushes to a registry, and deploys via **Helm/`azd`/`kubectl`/App Service** — with **environments + approvals** (delivery) or straight-through (deployment) and strategies like **rolling/blue-green/canary** (driven by observability).
- Keep **secrets** in the CI secret store / OIDC (never in repo), scan the **supply chain** (vulnerabilities, SBOM, image signing), and use **least-privilege** deploy identities.

→ Next: [02-AppService.md](../35-Azure/02-AppService.md)
