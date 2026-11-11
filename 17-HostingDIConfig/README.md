# Chapter 17 — Hosting, Dependency Injection & Configuration

> The shared application model: the Generic Host (`IHost`), dependency injection (`IServiceProvider`), layered configuration (`IConfiguration`), the Options pattern (`IOptions<T>`), and logging (`ILogger<T>`). ASP.NET Core apps, console workers, gRPC services and Azure Functions (isolated worker) all run on the same machinery. Master it once, and every later application chapter builds on it.

**Prerequisites**: generics ([Chapter 04](../04-Generics/README.md)), interfaces ([Chapter 02](../02-OOP/README.md)), async/await ([Chapter 08](../08-Concurrency/README.md)). DI as a *design principle* (why inject at all, pure DI, composition root) is covered in [36-BestPractices/12-DependencyInjection.md](../36-BestPractices/12-DependencyInjection.md); this chapter covers the **container and host mechanics**.

**Time to read**: ~9–11 hours.

---

## What's in this chapter

### Part A — Host & DI

| File | What it covers |
|---|---|
| [01-GenericHost.md](01-GenericHost.md) | `Host.CreateApplicationBuilder`, `IHost`, the startup/shutdown lifecycle, `IHostedService`, `BackgroundService`. |
| [02-DependencyInjection.md](02-DependencyInjection.md) | `IServiceCollection`/`IServiceProvider`, registration patterns, factories, `TryAdd*`, resolution rules. |
| [03-Lifetimes.md](03-Lifetimes.md) | Singleton/Scoped/Transient, captive dependencies, scopes, `IServiceScopeFactory`, disposal. |
| [04-OpenGenericsInDI.md](04-OpenGenericsInDI.md) | Registering open generics (`typeof(IRepository<>)`) and overriding closed types. |
| [05-Keyed.md](05-Keyed.md) | Keyed services (.NET 8+): `AddKeyedSingleton`, `[FromKeyedServices]`. |
| [06-Decorate.md](06-Decorate.md) | Decorators: manual decoration, Scrutor, when to decorate. |

### Part B — Configuration & Options

| File | What it covers |
|---|---|
| [07-IConfiguration.md](07-IConfiguration.md) | The layered, flat string-dictionary model; sections, arrays, binding, reload, secrets overview. |
| [08-ConfigProviders.md](08-ConfigProviders.md) | JSON, environment variables, command line, User Secrets, Key Vault, in-memory, custom providers. |
| [09-ConfigLayering.md](09-ConfigLayering.md) | Override order, environment-specific files, debugging "which value won". |
| [10-ConfigReload.md](10-ConfigReload.md) | Reload on file change, `IChangeToken`, `IOptionsMonitor<T>`. |
| [11-Options.md](11-Options.md) | The Options pattern: the three accessors, `OptionsBuilder`, `IConfigureOptions`, `PostConfigure`, named options. |
| [12-OptionsValidation.md](12-OptionsValidation.md) | DataAnnotations, `[OptionsValidator]` source generator, `IValidateOptions<T>`, FluentValidation, `ValidateOnStart`. |
| [13-Secrets.md](13-Secrets.md) | User Secrets, Key Vault, managed identity, rotation, never-in-repo patterns. |
| [14-LoggingPrimer.md](14-LoggingPrimer.md) | `ILogger<T>` basics, message templates, scopes, `[LoggerMessage]`. The deep version is [Chapter 26 — Observability](../26-Observability/README.md). |

### Practice

| File | What it covers |
|---|---|
| [Questions.md](Questions.md) | Drilling questions on host, DI, configuration and options. |
| [Coding.md](Coding.md) | Build a worker, register services, layer configuration, validate and hot-reload options, write a custom provider. |

---

## Learning objectives

After this chapter you should be able to:
- Stand up a host with logging, configuration and DI in minutes.
- Choose appropriate service lifetimes and spot captive-dependency bugs.
- Run long-lived work in a `BackgroundService`, with a scope per work item.
- Layer configuration sources and predict which value wins.
- Use the Options pattern correctly: pick the right accessor and validate at startup.
- Keep secrets out of source control, in both development and production.

→ Begin: [01-GenericHost.md](01-GenericHost.md)
