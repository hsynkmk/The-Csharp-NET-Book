# Docker

## What it is

Containers are the dominant deployment unit for server-side .NET: a container bundles your app and its runtime into a portable image that runs identically on any host with a container runtime. .NET has first-class container support — both a hand-written **multi-stage Dockerfile** and a **Dockerfile-less** SDK publish (`dotnet publish` directly to an image). The keys to a good .NET container are: **multi-stage builds** (build with the SDK, run on a small runtime image), **layer caching** (restore before copying source), and **choosing the right base image** (size vs compatibility).

```dockerfile
# Multi-stage Dockerfile
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["MyApi.csproj", "./"]
RUN dotnet restore                       # cached layer — only re-runs if the csproj changes
COPY . .
RUN dotnet publish -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final   # small runtime-only image
WORKDIR /app
COPY --from=build /app .
ENTRYPOINT ["dotnet", "MyApi.dll"]
```

## Why it exists

"Works on my machine" usually comes down to differences in OS packages, runtime versions and configuration. A container image packages the app **with** its runtime and OS dependencies into an immutable artifact that runs the same on a laptop, in CI and in production. It's also the unit every modern platform (Kubernetes, Container Apps, App Service, ECS) deploys.

---

## Multi-stage builds

A multi-stage Dockerfile uses **two images**: a large **SDK image** to compile/publish, and a small **runtime image** to actually run — copying only the published output into the final stage. This keeps the shipped image small (no compilers, no SDK) while still building inside Docker:

- **`build` stage**: `mcr.microsoft.com/dotnet/sdk` — has the full SDK to `restore`/`publish`.
- **`final` stage**: `mcr.microsoft.com/dotnet/aspnet` (or `runtime` for non-web) — only the runtime needed to execute.

The final image contains your app + the runtime, not the build toolchain — dramatically smaller and more secure (less attack surface).

---

## Layer caching — order matters

Docker caches each layer and reuses it if its inputs haven't changed. The classic optimization: **copy the project file and `restore` *before* copying the full source**, so the (slow) NuGet restore layer is cached and only re-runs when dependencies change — not on every source edit:

```dockerfile
COPY ["MyApi.csproj", "./"]
RUN dotnet restore          # ← cached unless the csproj changes
COPY . .                    # source changes invalidate from here down only
RUN dotnet publish -c Release -o /app --no-restore
```

Without this ordering, any source change busts the cache back to `restore`, making every build re-download all packages — slow. Order Dockerfile steps from least- to most-frequently-changing.

---

## Base image choices

The runtime base image trades **size, compatibility, and security**:

| Image | Base | Size | Notes |
|---|---|---|---|
| `aspnet:10.0` | Debian | medium | default; broad compatibility |
| `aspnet:10.0-alpine` | Alpine (musl) | small | tiny, but musl libc — test native deps |
| `aspnet:10.0-noble-chiseled` | Ubuntu Chiseled | very small | minimal, **no shell**, non-root, low CVE surface ([03-ChiseledImages.md](03-ChiseledImages.md)) |
| `aspnet:10.0-azurelinux` | Azure Linux | small | Microsoft's distro |

- **Debian** (default) — most compatible, larger.
- **Alpine** — very small, but uses **musl** libc (not glibc); some native dependencies need the musl RID (`linux-musl-x64`) and testing.
- **Chiseled** — Microsoft's ultra-minimal images: no package manager, **no shell**, runs as **non-root**, far fewer CVEs — the modern recommendation for production ([03-ChiseledImages.md](03-ChiseledImages.md)).

Smaller images mean faster pulls, less storage, and a smaller attack surface — prefer Chiseled/Alpine for production unless a dependency needs the fuller Debian image.

---

## Dockerfile-less publish (SDK container build)

.NET can build a container image **without a Dockerfile** using the SDK's built-in container support:

```bash
dotnet publish -c Release --os linux --arch x64 /t:PublishContainer
# or configure in the .csproj:
#   <EnableSdkContainerSupport>true</EnableSdkContainerSupport>
#   <ContainerBaseImage>mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled</ContainerBaseImage>
```

This produces an OCI image directly from `dotnet publish`, using sensible defaults (multi-layer, non-root, Chiseled base) — no Dockerfile to maintain. It's the simplest path for standard apps; use a hand-written Dockerfile when you need custom build steps, native deps, or fine control.

---

## Container best practices

- **Run as non-root** — Chiseled images default to this; otherwise add a non-root `USER`. Reduces blast radius if compromised.
- **`EXPOSE`/ports** — ASP.NET Core in containers listens on port 8080 by default (modern images); configure via `ASPNETCORE_HTTP_PORTS`.
- **Health checks** — define container/orchestrator health probes hitting your `/health` and `/alive` endpoints ([Ch26 §10](../26-Observability/10-HealthChecks.md)).
- **Configuration via environment** — pass config as env vars ([Ch17 §08](../17-HostingDIConfig/08-ConfigProviders.md)); don't bake secrets into the image ([Ch17 §13](../17-HostingDIConfig/13-Secrets.md)).
- **Graceful shutdown** — the host handles SIGTERM to drain requests; ensure your app respects cancellation ([Ch17 §01](../17-HostingDIConfig/01-GenericHost.md)).
- **`.dockerignore`** — exclude `bin/`, `obj/`, `.git/` so they don't bloat the build context or bust caching.

---

## A production-grade multi-arch Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY Directory.Packages.props Directory.Build.props ./
COPY src/Shop.Api/Shop.Api.csproj src/Shop.Api/
RUN dotnet restore src/Shop.Api/Shop.Api.csproj -a $TARGETARCH          # cached unless project files change
COPY . .
RUN dotnet publish src/Shop.Api/Shop.Api.csproj -c Release -a $TARGETARCH --no-restore -o /app

FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled AS final        # small, no shell, non-root
WORKDIR /app
COPY --from=build /app .
USER $APP_UID                                                            # the built-in non-root 'app' user
ENTRYPOINT ["dotnet", "Shop.Api.dll"]
```

- `--platform=$BUILDPLATFORM` plus `-a $TARGETARCH` cross-compiles. Build `linux/amd64` and `linux/arm64` images from one Dockerfile with `docker buildx build --platform linux/amd64,linux/arm64`, without slow emulation of the SDK stage.
- A **`.dockerignore`** (`bin/`, `obj/`, `.git/`, `*.user`) keeps the build context small and stops stale build output leaking into the image.

## Defaults of the official .NET images (8+)

- ASP.NET Core images listen on **port 8080** (`ASPNETCORE_HTTP_PORTS=8080`), not 80, because non-root processes can't bind to ports below 1024.
- Images include a **non-root `app` user** (`APP_UID`, UID 1654). Run as it.
- Tags: `10.0` (Debian-based default, or Ubuntu-based depending on version), `10.0-noble`, `10.0-alpine`, `10.0-noble-chiseled` ([03-ChiseledImages.md](03-ChiseledImages.md)). **Pin** a specific tag, or better a digest, in production so rebuilds are reproducible, and update deliberately to pick up security patches.

## No Dockerfile at all: SDK container publishing

```bash
dotnet publish src/Shop.Api -c Release /t:PublishContainer   -p:ContainerRepository=shop-api -p:ContainerImageTag=1.4.2   -p:ContainerFamily=noble-chiseled -p:ContainerRegistry=myregistry.azurecr.io
```

The SDK picks the right base image, layers your app on top, and pushes to a registry, all without Docker installed. It works for console apps and workers too.

---

## Common bugs
### Building on the SDK image as the final image

Shipping the SDK image (with compilers) is huge and insecure. Use **multi-stage** builds — publish on the SDK image, run on the small runtime image.

### Cache-busting layer order

Copying all source before `restore` invalidates the restore layer on every edit, re-downloading packages each build. Copy the csproj and `restore` first, then the source.

### Alpine native-dependency surprises

Alpine uses musl, not glibc — some native libraries fail or need the `linux-musl-x64` RID. Test native deps on Alpine; use Debian/Chiseled if they don't cooperate.

### Baking secrets into the image

Secrets in the image (or layers) leak — anyone with the image can read them. Inject secrets at runtime (env/secret store — [Ch17 §13](../17-HostingDIConfig/13-Secrets.md)), never in the Dockerfile.

### Missing `.dockerignore`

Without it, `bin/obj/.git` get copied into the build context, bloating it and busting cache. Always include a `.dockerignore`.

---

## Performance notes

Layer order drives build speed: restore before copying source. Image size drives pull time and therefore scale-out speed and cold starts. Chiseled + trimmed (or Native AOT on `runtime-deps`) images can be under 30 MB, versus 200 MB or more for full SDK-based images. The GC is container-aware (memory limits, CPU quotas), so set Kubernetes resource limits rather than tuning the GC manually ([09-MemoryPerformance/02-GarbageCollection.md](../09-MemoryPerformance/02-GarbageCollection.md)).

## When to use / when to avoid

- **Use** containers for anything deployed to Kubernetes, Container Apps or modern PaaS, and for reproducible local dependencies.
- **Avoid** shipping the SDK image to production, running as root, or using `latest` tags in production manifests.

---

## Summary

- Containerize .NET with a **multi-stage Dockerfile** (build on the **SDK** image, run on a small **runtime** image — `aspnet`/`runtime`) or the **Dockerfile-less SDK build** (`/t:PublishContainer`) for standard apps.
- Optimize **layer caching** by copying the **csproj + `restore` before** the full source, so package restore is cached and only re-runs when dependencies change.
- Choose the **base image** by size/compatibility/security: Debian (default, compatible), **Alpine** (tiny, musl — test native deps), **Chiseled** (ultra-minimal, **no shell**, **non-root**, low CVEs — the production recommendation).
- Follow container best practices: **non-root**, env-based config (no baked secrets), **health probes** to `/health`/`/alive`, graceful SIGTERM shutdown, and a **`.dockerignore`**.

→ Next: [03-ChiseledImages.md](03-ChiseledImages.md)
