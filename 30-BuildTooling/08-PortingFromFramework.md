# Porting from .NET Framework

## What it is

A practical path for moving an application from .NET Framework 4.x to modern .NET: what to check first, in which order to move, and how to keep the app in production the whole time.

```xml
<!-- The middle of most migrations: one library, used by the old app and the new one -->
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFrameworks>net48;net10.0</TargetFrameworks>
  </PropertyGroup>
</Project>
```

## Why it exists

.NET Framework 4.8.1 still gets security fixes together with Windows, so nothing forces you to move this year. But it gets no new features, new library versions drop it, and it runs only on Windows. An app that you still change every week is worth moving. An app that nobody touches may be fine where it is. Decide that first, because a port costs months and customers see no new feature.

---

## Step 1: find the blockers

Look for these before you estimate anything:

| You use | On modern .NET |
|---|---|
| ASP.NET MVC 5, Web API 2 | ASP.NET Core. Controllers look similar; filters, modules and startup are different |
| **Web Forms** | Not available. Rewrite the pages in Razor Pages or Blazor |
| WCF client | Supported packages (`System.ServiceModel.*`) |
| WCF server | **CoreWCF** if clients can't change; otherwise gRPC or HTTP APIs |
| Entity Framework 6 | EF6 runs on modern .NET too. Move to EF Core later, as its own project |
| `BinaryFormatter` | Throws since .NET 9. Use JSON or another format, and convert stored data |
| Remoting, creating AppDomains | Not available. Use gRPC or pipes, and separate processes or `AssemblyLoadContext` |
| Workflow Foundation | Not available. CoreWF is a community port |
| `System.Drawing.Common` | Windows only. Use another image library on Linux |
| Registry, event log, Windows services | Work on Windows through the `Microsoft.Windows.Compatibility` package |
| `web.config` / `ConfigurationManager` | `appsettings.json` and options. The `System.Configuration.ConfigurationManager` package helps in between |

The compiler finds only some of these. Members such as `AppDomain.CreateDomain`, `Thread.Abort` and `BeginInvoke` on a delegate **exist and throw `PlatformNotSupportedException` when called**. The analyzer rule `CA1416` warns about Windows-only APIs; the rest you find with tests.

Third-party packages are often the longest item. List them all and write down: works, needs a new version, or has no replacement.

**Tools.** The .NET Upgrade Assistant and `try-convert` are deprecated. Microsoft's replacement is the GitHub Copilot modernization agent in Visual Studio, which analyzes the solution, writes a plan and makes the changes as commits. It needs a Copilot plan. Treat its result like any pull request: read it and test it.

---

## Step 2: prepare inside .NET Framework

Do this work on the old runtime, in small releases. Every item is useful even if the port is cancelled.

1. Write tests for the important behaviour. Tests of the public HTTP behaviour are best, because they run against the old and the new app.
2. Convert projects to the SDK style and `packages.config` to `PackageReference`. (Old ASP.NET web projects themselves can stay as they are.)
3. Update packages to versions that support both worlds.
4. Move logic out of controllers, pages and `Global.asax` into class libraries.
5. Hide `HttpContext.Current`, `ConfigurationManager` and static state behind small interfaces.

---

## Step 3: libraries first, from the bottom up

Start with the projects that reference no other project, and work upwards. Pick a target:

- **`netstandard2.0`** if the code needs nothing special. One build works for both sides.
- **`net48;net10.0`** if some code must differ:

```csharp
public static string Hash(byte[] data)
{
#if NET
    return Convert.ToHexString(SHA256.HashData(data));
#else
    using (var sha = SHA256.Create())
        return BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "");
#endif
}
```

Keep `#if` blocks few and small. If a file is full of them, make two files behind one interface.

Once a library builds for both, run its tests on both. Some differences don't show up in the compiler:

- **Text**: modern .NET uses ICU for culture data. `"Hel\0lo".IndexOf("\0")` finds position 3 on .NET Framework and 0 on modern .NET. Use `StringComparison.Ordinal` for anything that isn't text for people.
- **Numbers**: `double.ToString()` gives the shortest text that reads back to the same value, for example `0.30000000000000004` instead of `0.3`.
- **Encodings**: `Encoding.Default` is UTF-8, not the Windows code page. For the old one, add `System.Text.Encoding.CodePages` and call `Encoding.RegisterProvider(CodePagesEncodingProvider.Instance)`.
- **Hash codes**: `string.GetHashCode()` is different in every process. Never store it.

---

## Step 4: move the web app route by route

A small app can be moved in one go. For a large one, put a new ASP.NET Core app in front. It answers the routes it already has and sends everything else to the old app.

```mermaid
flowchart LR
    B[Browser] --> N[New app<br/>ASP.NET Core + YARP]
    N -->|moved routes| H[Own endpoints]
    N -->|everything else| O[Old app<br/>.NET Framework]
    H --> D[(Same database)]
    O --> D
```

```csharp
builder.Services.AddReverseProxy();                         // package Yarp.ReverseProxy
builder.Services.AddSystemWebAdapters()                     // package Microsoft.AspNetCore.SystemWebAdapters.CoreServices
    .AddRemoteAppClient(options =>
    {
        options.RemoteAppUrl = new Uri(builder.Configuration["RemoteAppUri"]!);
        options.ApiKey = builder.Configuration["RemoteAppApiKey"]!;     // a GUID that both apps know
    })
    .AddAuthenticationClient(isDefaultScheme: true);        // ask the old app who the user is

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.UseSystemWebAdapters();

app.MapControllers();                                       // what has been moved
app.MapForwarder("/{**catch-all}", app.Configuration["RemoteAppUri"]!)
   .WithOrder(int.MaxValue)                                 // only if nothing else matched
   .ShortCircuit();
```

The **System.Web adapters** solve the two problems that usually stop this plan. They give shared libraries an `HttpContext` that works in both apps, and they let the new app use the old app's sign-in and session through HTTP calls. Each such call costs a round trip. So move sign-in early and get rid of session when you can.

Choose the order by value and risk: first one small, read-only route to prove the deployment, then the routes you change most. Routes that never change go last, or never.

From the outside, the old app must be reachable only through the new one.

---

## What changes in web code

| ASP.NET | ASP.NET Core |
|---|---|
| `Global.asax`, `Startup` | `Program.cs` |
| HTTP modules and handlers | Middleware ([Ch18 §05](../18-AspNetCore/05-Middleware.md)) and endpoints |
| `HttpContext.Current` | `HttpContext` in the endpoint, or `IHttpContextAccessor` |
| `ApiController` and `Controller` | One `ControllerBase` |
| `IHttpActionResult`, `HttpResponseMessage` | `IActionResult`, `TypedResults` |
| `Session["x"]` holding any object | `byte[]` and strings only |
| Forms authentication, `MachineKey` | Cookie authentication, Data Protection ([Ch23 §08](../23-Security/08-DataProtection.md)) |
| Newtonsoft.Json | `System.Text.Json`, which is stricter. `AddNewtonsoftJson()` keeps the old behaviour |

Two differences matter most in review:

- **No `SynchronizationContext`.** `.Result` no longer deadlocks in the classic way, but it still blocks thread pool threads. Two parallel continuations of one request may now run at the same time, so shared fields need care.
- **JSON output.** Property names become camelCase by default in ASP.NET Core. Compare real responses of both apps before you switch a route.

---

## Common bugs

### Porting and redesigning at the same time

If the new app has a new architecture, a new database schema and new behaviour, nobody can tell a bug from a decision. Port first with the same behaviour, then improve.

### Moving to EF Core in the same step

EF Core translates LINQ differently and handles lazy loading and cascades differently. EF6 works on modern .NET, so postpone it.

### Two apps that write the same table with different rules

While both apps run, a validation or a cached value that exists in only one of them gives strange data. Move all writes for one table together.

### No date for the end

The proxy setup is comfortable, and the last 20% can stay forever. Agree on what will be moved, what will be deleted, and when the old app is switched off.

---

## Summary

- Decide whether the port is worth it, then look for blockers: Web Forms, WCF server, `BinaryFormatter`, AppDomains and old packages.
- Prepare on the old runtime with tests, SDK-style projects and logic in libraries.
- Move libraries from the bottom up with `netstandard2.0` or two targets, and run the tests on both.
- Move a large web app route by route behind YARP, and let the System.Web adapters share sign-in and session.
- Keep the behaviour the same during the port. EF Core and new designs come afterwards.

→ Next: [32-Performance](../32-Performance/README.md)
