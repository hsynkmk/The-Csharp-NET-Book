# CORS, Proxies & Security Headers

## What it is

Three topics that rarely show up on `localhost` and always show up in production:

- **CORS**: may JavaScript from another origin read your responses?
- **Forwarded headers**: your app sits behind a proxy, so who is the real client, and did they use HTTPS?
- **Security headers**: instructions that make the browser stricter with your pages.

```csharp
var app = builder.Build();

app.UseForwardedHeaders();      // first: fixes the scheme and client IP for everything below
app.UseExceptionHandler();
app.UseHsts();
app.UseHttpsRedirection();
app.UseCors("spa");             // before authentication
app.UseAuthentication();
app.UseAuthorization();
```

## Why it exists

All three are about trust between machines you don't control: the browser, the proxy and your app. The defaults are strict, which is good. But it means the first deployment often fails with a CORS error or an endless HTTPS redirect, and the quick fixes found online (`AllowAnyOrigin`, trust every proxy) remove the protection.

---

## CORS

An **origin** is scheme + host + port. `https://shop.example.com` and `https://api.example.com` are two origins. By default, a browser doesn't let a script from one origin read responses from another. **CORS** (Cross-Origin Resource Sharing) is how your API says "this origin may".

For anything other than a simple request, the browser asks first:

```mermaid
sequenceDiagram
    participant P as Page on<br/>shop.example.com
    participant B as Browser
    participant A as api.example.com
    P->>B: fetch PUT /products/1
    B->>A: OPTIONS /products/1 (preflight)
    A-->>B: 204, allowed origin, methods, headers
    B->>A: PUT /products/1
    A-->>B: 204, Access-Control-Allow-Origin
    B-->>P: response
```

```csharp
builder.Services.AddCors(options => options.AddPolicy("spa", policy => policy
    .WithOrigins("https://shop.example.com")        // exact: no path, no slash at the end
    .WithMethods("GET", "PUT")
    .WithHeaders("content-type", "if-match")
    .WithExposedHeaders("ETag")                     // else the script can't read this header
    .SetPreflightMaxAge(TimeSpan.FromMinutes(10))));  // fewer OPTIONS requests

app.UseCors("spa");                                 // for all endpoints
app.MapGet("/public/rates", GetRates).RequireCors("open");   // or per endpoint
```

What to know before you change the policy:

- **CORS doesn't protect your server.** A `GET` from an origin that isn't allowed still reaches the endpoint, runs and returns 200. The browser only hides the answer from the script. `curl` and other servers ignore CORS completely. Authentication protects the server.
- **CORS doesn't replace CSRF protection.** A plain form `POST` needs no preflight. See [Ch23 §09](../23-Security/09-Antiforgery.md).
- **Cookies need two switches**: `.AllowCredentials()` on the server and `credentials: "include"` in `fetch`. `AllowAnyOrigin()` together with `AllowCredentials()` throws an `InvalidOperationException`, because it would let every website act as the signed-in user. `SetIsOriginAllowed(_ => true)` has exactly that effect and doesn't throw. Don't use it.
- **You may not need it.** If the frontend and the API share an origin, through a proxy that sends `/api` to the backend, there is no CORS at all.

When the browser reports a CORS error, look at the response first. If a proxy answered with 502, or a middleware before `UseCors` answered, the header is missing and the browser blames CORS for a different problem.

---

## Behind a reverse proxy

In production the client usually talks to nginx, a load balancer or an ingress. The proxy ends TLS and opens a new connection to your app. So without help, your app sees plain `http` and the proxy's IP address:

```mermaid
flowchart LR
    C[Client<br/>203.0.113.7] -->|https| P[Proxy<br/>10.0.0.5]
    P -->|"http<br/>X-Forwarded-For: 203.0.113.7<br/>X-Forwarded-Proto: https"| A[Your app]
```

What breaks: `UseHttpsRedirection` redirects forever, OIDC sign-in builds `http://` return URLs, generated links are wrong, and per-IP rate limiting puts all users into one bucket.

The forwarded headers middleware copies the values back into `HttpContext`:

```csharp
builder.Services.Configure<ForwardedHeadersOptions>(options =>
{
    options.ForwardedHeaders = ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto;
    options.KnownIPNetworks.Add(System.Net.IPNetwork.Parse("10.0.0.0/8"));   // .NET 10+; KnownNetworks before
});

app.UseForwardedHeaders();   // before everything that reads the scheme or the IP
```

**Only trust your own proxies.** `X-Forwarded-For` is an ordinary header that anybody can send. If the app trusts it from everyone, a client can pretend to have any address. So the middleware ignores these headers unless the connection comes from a known proxy, and by default only the local machine is known. Since the 2025 updates (8.0.17, 9.0.6) this check also covers `X-Forwarded-Proto` when it is used alone. Apps that never listed their proxy suddenly got redirect loops.

If a client sends a fake value, the proxy adds the real address at the end:

```
X-Forwarded-For: 1.1.1.1, 203.0.113.7
                 fake     added by your proxy
```

The middleware reads from the right and takes one entry (`ForwardLimit = 1`), so it finds `203.0.113.7`. With two proxies in a row, for example a CDN and an ingress, set the limit to 2 and list both networks.

Setting the environment variable `ASPNETCORE_FORWARDEDHEADERS_ENABLED=true` turns the middleware on and trusts **every** sender. That is fine only when the app can't be reached except through the proxy.

If it doesn't work, set the log level of `Microsoft.AspNetCore.HttpOverrides` to `Debug`. It prints `Unknown proxy: 10.0.0.5`, which is the address to add.

---

## HTTPS and HSTS

`UseHttpsRedirection` sends `http` requests to `https`. The very first request is still unprotected, and that is the one an attacker on a public network waits for. **HSTS** closes the gap: the browser remembers to use only HTTPS for this domain.

```csharp
builder.Services.AddHsts(options => options.MaxAge = TimeSpan.FromDays(365));

if (!app.Environment.IsDevelopment()) app.UseHsts();
app.UseHttpsRedirection();
```

- The header is sent only on HTTPS responses, and never for `localhost`. Behind a proxy it needs working forwarded headers.
- **You can't take it back quickly.** A browser that saw the header refuses `http` until `MaxAge` is over. Start with a short time and check that every host works. Add `IncludeSubDomains` only when *all* subdomains have HTTPS.
- For an API, don't rely on the redirect. A client that sends its token over `http` has already leaked it. Better: don't listen on `http` at all.

---

## Security headers

ASP.NET Core doesn't add these for you. A small middleware is enough:

```csharp
app.Use(async (context, next) =>
{
    var headers = context.Response.Headers;
    headers.XContentTypeOptions = "nosniff";                          // don't guess content types
    headers["Referrer-Policy"] = "strict-origin-when-cross-origin";   // don't leak full URLs
    headers.ContentSecurityPolicy = "default-src 'none'; frame-ancestors 'none'";   // for a JSON API
    await next();
});
```

The strongest one is **CSP** (`Content-Security-Policy`). It lists where scripts, styles and images may come from. If an attacker manages to put a `<script>` into your page, the browser refuses to run it. The policy above allows nothing, which suits an API. A page needs more, for example:

```
default-src 'self'; script-src 'self' 'nonce-R4nd0m'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Here a script runs only if it comes from your origin or carries this response's nonce, a new random value each time. Avoid `'unsafe-inline'` for scripts: it switches off the main benefit. Introduce a policy with `Content-Security-Policy-Report-Only`, which reports what it *would* block, and fix the reports before you enforce it.

`frame-ancestors 'none'` stops other sites from putting your page in a frame to steal clicks. It replaces the older `X-Frame-Options`. You don't need `X-XSS-Protection` any more; browsers removed the feature behind it.

The [SecurityBook](https://github.com/hsynkmk/SecurityBook) explains the attacks behind these headers in more depth.

---

## Common bugs

### A slash at the end of an origin

`WithOrigins("https://shop.example.com/")` matches nothing, and there is no warning at startup. The same goes for an origin with a path. Write the origin exactly as the browser sends it: scheme, host, and the port if it isn't the default one.

### `UseCors` in the wrong place

It must run after `UseRouting` (if you call that yourself) and before `UseAuthorization`. A preflight request carries no token, so if authorization runs first, it rejects the preflight and the real request never happens.

### Clearing the proxy lists to "make it work"

`KnownProxies.Clear(); KnownIPNetworks.Clear();` trusts everybody. If the app is reachable from outside the proxy, audit logs and IP rate limits can be faked. Add the proxy's network instead.

### The proxy doesn't send the headers

The middleware can only read what arrives. nginx needs `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` and `proxy_set_header X-Forwarded-Proto $scheme;`.

### Headers added after the response started

Adding a header after the first byte of the body throws. Set headers before `next()`, or register them with `Response.OnStarting`.

---

## Summary

- CORS relaxes a **browser** rule so a script from another origin can read your responses. It isn't access control. Name the origins, methods and headers exactly.
- Behind a proxy, call `UseForwardedHeaders` first and list the proxies you trust. Otherwise the app sees `http` and the wrong client IP, or believes forged ones.
- HSTS makes browsers use HTTPS only. Increase `MaxAge` step by step, because you can't undo it quickly.
- Add `nosniff`, a referrer policy and a CSP yourself. Roll out a CSP in report-only mode first.

→ Next: [06-OutputCaching.md](../20-DataAndCaching/06-OutputCaching.md)
