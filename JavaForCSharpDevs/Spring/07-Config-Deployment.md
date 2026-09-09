# Spring 07 — Configuration & Deployment

> Maps to [Deployment-Perf](../../18-Study/21-Deployment-Perf-Tooling.md). `appsettings.json` + `IOptions<T>` become **`application.yml` + `@ConfigurationProperties`**, and `dotnet publish` becomes a **Spring Boot fat JAR**.

---

## ⚡ TL;DR

1. **`application.yml`/`application.properties`** is the config file (≈ `appsettings.json`), with **profiles** (`application-prod.yml`) ≈ `appsettings.{Environment}.json`.
2. **`@ConfigurationProperties`** binds a config section to a typed (preferably record) bean — the idiomatic, validated `IOptions<T>`.
3. **Layered config with precedence:** command-line args > env vars > profile files > base file — same "later source wins" model as .NET's configuration providers. Env vars use `RELAXED_BINDING` (`MY_APP_PORT` → `my.app.port`).
4. **One deployable artifact:** the Spring Boot **fat/uber JAR** bundles your code + all dependencies + an embedded Tomcat, so `java -jar app.jar` runs anywhere with a JRE (≈ self-contained `dotnet publish`).
5. **Containers:** layered JARs + buildpacks (`mvn spring-boot:build-image`) produce optimized Docker images; the JVM is container-aware for memory/CPU limits.

---

## ASP.NET Core → Spring mapping

| ASP.NET Core / .NET | Spring Boot |
|---|---|
| `appsettings.json` | `application.yml` / `.properties` |
| `appsettings.{Env}.json` | `application-{profile}.yml` |
| `ASPNETCORE_ENVIRONMENT` | `SPRING_PROFILES_ACTIVE` |
| `IConfiguration` | `Environment` / `@Value` |
| `IOptions<T>` / `Configure<T>` | `@ConfigurationProperties` bean |
| `IOptionsMonitor<T>` | `@RefreshScope` (Spring Cloud) |
| user secrets / Key Vault | env vars / Spring Cloud Config / Vault |
| `dotnet publish` (self-contained) | fat JAR (`spring-boot-maven-plugin`) |
| `Dockerfile` (runtime image) | layered JAR / buildpacks |
| Kestrel | embedded Tomcat (default) / Netty / Jetty |
| `launchSettings.json` | run config / `application.yml` + args |

---

## ✅ Same as C#

- Layered configuration from multiple sources with a defined precedence order.
- Environment-specific overrides via profiles/environments.
- Strongly-typed config binding with validation.
- Single self-contained deployable; containerization as first-class.
- Secrets sourced from the environment / a secrets manager, never committed.

---

## 🔀 Key differences

### 1. `application.yml` + profiles

```yaml
# application.yml (base)
server:
  port: 8080
app:
  feature:
    cache: true
  api:
    base-url: https://api.example.com
    timeout: 5s

---
# profile-specific (same file, separated by ---, or a separate application-prod.yml)
spring:
  config:
    activate:
      on-profile: prod
server:
  port: 80
app:
  api:
    base-url: https://prod.api.example.com
```

Activate a profile with `SPRING_PROFILES_ACTIVE=prod` (≈ `ASPNETCORE_ENVIRONMENT=Production`)
or `--spring.profiles.active=prod`. YAML is the norm; `.properties` is the flat alternative.

### 2. Typed config binding (`IOptions<T>` analog)

```java
@ConfigurationProperties(prefix = "app.api")
@Validated
public record ApiProperties(
    @NotBlank String baseUrl,
    @NotNull Duration timeout          // "5s" binds to Duration automatically
) {}

// enable scanning of @ConfigurationProperties
@ConfigurationPropertiesScan
@SpringBootApplication
public class Application { public static void main(String[] a) { SpringApplication.run(Application.class, a); } }

// inject the typed bean (no IOptions<T> wrapper needed)
@Service
class ApiClient {
    private final ApiProperties props;
    ApiClient(ApiProperties props) { this.props = props; }   // props.baseUrl(), props.timeout()
}
```

```csharp
// C# equivalent
builder.Services.Configure<ApiOptions>(builder.Configuration.GetSection("app:api"));
// inject IOptions<ApiOptions> options; options.Value.BaseUrl
```

Note you inject the properties object **directly** (not wrapped in `IOptions<T>`). `@Validated`
fails fast at startup on invalid config — a nice improvement over runtime `IOptions` validation.

### 3. Quick values and environment binding

```java
@Value("${server.port}")                 // single value, like config["..."]
private int port;

@Value("${app.feature.cache:false}")     // with default after the colon
private boolean cacheEnabled;
```

Environment variables bind with **relaxed rules**: `APP_API_BASEURL` (or `APP_API_BASE_URL`)
maps to `app.api.base-url`. Precedence (highest first): command-line args → `SPRING_*` env
vars → profile files → `application.yml` → defaults — the same "last wins" layering as .NET's
configuration providers.

### 4. Packaging: the fat JAR

```bash
mvn clean package                  # produces target/app-1.0.0.jar (executable, all deps inside)
java -jar target/app-1.0.0.jar     # runs — embedded Tomcat starts, no external server needed
java -jar app.jar --server.port=9090 --spring.profiles.active=prod   # override config via args
```

The `spring-boot-maven-plugin` repackages into an executable JAR with a nested-JAR layout and
an embedded server. This is the single-artifact deploy model — closer to self-contained
`dotnet publish` than to "copy a DLL into IIS." (See [../16-BuildTooling.md](../16-BuildTooling.md).)

### 5. Containers — layered JARs & buildpacks

```bash
# Build an OCI image with no Dockerfile (Cloud Native Buildpacks)
mvn spring-boot:build-image -Dspring-boot.build-image.imageName=myapp:1.0
```

Or a hand-written, layer-friendly Dockerfile:

```dockerfile
FROM eclipse-temurin:25-jre AS run
WORKDIR /app
COPY target/app-1.0.0.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
```

The JVM is **container-aware** — it reads cgroup CPU/memory limits and sizes the heap via
`-XX:MaxRAMPercentage` (no need to hardcode `-Xmx` per environment). For fastest startup/lowest
memory, compile to a native image with GraalVM (see [../15-InteropNative.md](../15-InteropNative.md)).

### 6. Externalized & refreshable config

- **Secrets:** never in `application.yml` — inject via env vars, mount files, or use Spring
  Cloud Config / HashiCorp Vault (≈ Key Vault / user secrets).
- **Refresh at runtime:** plain `@ConfigurationProperties` is read at startup; for live reload
  use Spring Cloud Config + `@RefreshScope` (≈ `IOptionsMonitor<T>` change tokens).

---

## 🪤 Traps for C# developers

- **YAML indentation is significant** — a mis-indented key silently nests wrong; prefer an IDE with schema support.
- **`@ConfigurationProperties` needs scanning/registration** — add `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`, else the bean isn't created.
- **`@Value` has no type safety or grouping** — prefer `@ConfigurationProperties` records for anything non-trivial.
- **Profile name mismatch** — `SPRING_PROFILES_ACTIVE` must match the `on-profile`/file suffix exactly; a typo silently ignores the overrides.
- **Property precedence surprises** — an env var or CLI arg can override your file without warning; know the order when "my config isn't applied."
- **Fat JAR ≠ runnable everywhere** — it still needs a compatible **JRE** on the host (or use a native image); mismatched JDK majors throw `UnsupportedClassVersionError`.
- **Heap not sized for the container** — older JVMs ignored cgroup limits and got OOM-killed; use a current JDK and `MaxRAMPercentage`.
- **Embedded server, not IIS/Kestrel-behind-IIS** — the app *is* the server; there's no separate host process to configure.

---

## 🎯 Idiom shift

- Configure with **`application.yml` + profiles**; activate via `SPRING_PROFILES_ACTIVE`.
- Bind config to **`@ConfigurationProperties` records** with `@Validated`; inject them directly (no `IOptions<T>`).
- Ship one **executable fat JAR** (`mvn package` → `java -jar`); override settings with CLI args/env vars.
- Containerize with **buildpacks or a slim Dockerfile**; let the JVM size the heap from container limits, or go **GraalVM native** for fast startup.
- Keep secrets in the **environment / a secrets manager**, never in the YAML.

← Back to the [Spring index](README.md) · [Guide home](../README.md)
