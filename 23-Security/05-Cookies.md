# Cookie Authentication

## What it is

Cookie authentication stores the user's identity in a **signed (and encrypted) cookie** that the browser automatically sends with every request. The server validates the cookie and reconstructs the `ClaimsPrincipal`. It's the natural fit for **server-rendered web apps** (MVC, Razor Pages, Blazor Server) where a browser maintains a session with one server-side app — and it's still the right choice there, despite tokens dominating API scenarios.

```csharp
builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme)
    .AddCookie(o => {
        o.LoginPath = "/account/login";
        o.ExpireTimeSpan = TimeSpan.FromHours(8);
        o.SlidingExpiration = true;
        o.Cookie.HttpOnly = true;                          // not readable by JS (XSS protection)
        o.Cookie.SecurePolicy = CookieSecurePolicy.Always;  // HTTPS only
        o.Cookie.SameSite = SameSiteMode.Lax;               // CSRF mitigation
    });

// Sign in (e.g., after validating credentials)
await HttpContext.SignInAsync(CookieAuthenticationDefaults.AuthenticationScheme, claimsPrincipal);
await HttpContext.SignOutAsync();   // sign out
```

`SignInAsync` issues the cookie (with the user's claims); the browser sends it automatically; `UseAuthentication` validates it and sets `HttpContext.User` ([01-AuthN-vs-AuthZ.md](01-AuthN-vs-AuthZ.md)).

## Why it exists

Browser-based apps need to remember who the user is between requests. An **HTTP-only, encrypted authentication cookie** is the simplest secure mechanism: the browser sends it automatically, JavaScript can't read it (which limits XSS damage), and ASP.NET Core encrypts and signs it with Data Protection. It's the default for server-rendered apps and for SPAs using the backend-for-frontend pattern.

---

## How it works (and why it's secure)

The cookie's contents (the claims) are **protected** by ASP.NET Core's **Data Protection** ([08-DataProtection.md](08-DataProtection.md)) — encrypted and signed with the app's key ring. So:
- The client **can't read or tamper** with the claims (it's encrypted, not just signed).
- The cookie is **opaque** to the browser — unlike a JWT, the client can't decode it.
- `HttpOnly` prevents JavaScript from accessing it (mitigating XSS theft); `Secure` restricts it to HTTPS; `SameSite` mitigates CSRF.

This is a key contrast with JWTs: a cookie is **encrypted server-side state-reference** (or encrypted claims) tied to the issuing app's keys, while a JWT is a **client-readable, self-contained** token. Cookies are inherently **revocable** server-side (you control the session); JWTs aren't easily ([03-JWT.md](03-JWT.md)).

---

## Cookie auth vs JWT bearer — choosing

| | Cookie auth | JWT bearer |
|---|---|---|
| Carrier | cookie (auto-sent by browser) | `Authorization` header (client adds it) |
| Best for | **server-rendered web apps** (same-origin browser) | **APIs, SPAs, mobile, microservices** |
| Client reads claims | no (encrypted) | yes (encoded) |
| Revocation | easy (server controls the session) | hard (stateless) |
| CSRF risk | yes (cookies auto-sent → need antiforgery) | no (header not auto-sent) |
| Cross-origin / cross-service | awkward | natural |

Use **cookies** when a browser talks to a single server-rendered app on the same origin — they're simpler, revocable, and the framework (Razor Pages/MVC) handles them with built-in antiforgery. Use **JWT bearer** for APIs, SPAs, mobile, and cross-service calls. (A SPA + API can use either — cookies via same-site setups, or tokens; cookies avoid storing tokens in JS-accessible storage, a real XSS consideration.)

---

## The CSRF caveat

Because the browser sends the auth cookie **automatically** on every request to the origin (including requests triggered by other sites), cookie auth is vulnerable to **Cross-Site Request Forgery (CSRF)** — a malicious site can cause the browser to make an authenticated request. Mitigations:
- **Antiforgery tokens** ([09-Antiforgery.md](09-Antiforgery.md)) — Razor Pages/MVC forms include and validate a token automatically; APIs accepting cookie auth need explicit antiforgery.
- **`SameSite` cookie attribute** (`Lax`/`Strict`) — the browser doesn't send the cookie on cross-site requests (a strong modern defense).

JWT bearer auth doesn't have this problem (the `Authorization` header isn't auto-sent cross-site), which is one reason tokens are preferred for APIs. With cookies, **always** use antiforgery + `SameSite`.

---

## Sliding expiration & sign-out

```csharp
o.ExpireTimeSpan = TimeSpan.FromHours(8);
o.SlidingExpiration = true;   // each request within the window extends the expiry (keeps active users logged in)
```

- **Absolute** expiry — the session ends at a fixed time. **Sliding** expiry — activity extends it (active users stay logged in; idle ones time out).
- **Sign-out** (`SignOutAsync`) clears the cookie. Because cookies reference server-controllable session state, you can also invalidate sessions server-side (e.g., on password change) — revocation that JWTs lack.

---

## Hardened cookie configuration

```csharp
builder.Services.AddAuthentication(CookieAuthenticationDefaults.AuthenticationScheme)
    .AddCookie(o =>
    {
        o.Cookie.Name = "__Host-shop";                   // __Host- prefix: Secure, Path=/, no Domain (can't be set by subdomains)
        o.Cookie.HttpOnly = true;                        // not readable by JavaScript
        o.Cookie.SecurePolicy = CookieSecurePolicy.Always;
        o.Cookie.SameSite = SameSiteMode.Lax;            // default; Strict for highest CSRF protection
        o.ExpireTimeSpan = TimeSpan.FromHours(8);
        o.SlidingExpiration = true;                      // reissue when more than half the lifetime has elapsed
        o.LoginPath = "/login";
        o.Events.OnRedirectToLogin = ctx =>              // before .NET 10: 401 for APIs (automatic since then)
        {
            if (ctx.Request.Path.StartsWithSegments("/api")) { ctx.Response.StatusCode = 401; return Task.CompletedTask; }
            ctx.Response.Redirect(ctx.RedirectUri); return Task.CompletedTask;
        };
    });

// Sign in
var principal = new ClaimsPrincipal(new ClaimsIdentity(claims, CookieAuthenticationDefaults.AuthenticationScheme));
await HttpContext.SignInAsync(principal, new AuthenticationProperties { IsPersistent = rememberMe });
```

## Revocation and server-side sessions

A cookie is **self-contained**: by default the server can't "log out" a stolen cookie before it expires. Mitigations:
- **`OnValidatePrincipal`** re-checks something server-side periodically. ASP.NET Core Identity's **security stamp** validation does this, and changing the password invalidates existing cookies ([02-AspNetIdentity.md](02-AspNetIdentity.md)).
- **`SessionStore` (`ITicketStore`)** keeps the authentication ticket server-side (for example in a distributed cache), and the cookie holds only a key. That gives smaller cookies and real revocation by deleting the entry.

## Multi-instance and container deployments

Cookies are protected with **Data Protection keys**. Every instance must share the same key ring, or a cookie issued by instance A is rejected by instance B, and every restart of an ephemeral container logs everyone out ([08-DataProtection.md](08-DataProtection.md)).

---

## Common bugs
### Using cookies for an API consumed cross-origin

Cookies are awkward cross-origin and carry CSRF risk. Use JWT bearer for APIs/SPAs/mobile/cross-service.

### Forgetting CSRF protection with cookie auth

Auto-sent cookies enable CSRF. Always use antiforgery tokens + `SameSite`. (Razor Pages does antiforgery automatically; don't disable it.)

### Not setting `HttpOnly`/`Secure`/`SameSite`

A cookie readable by JS (no `HttpOnly`) is stealable via XSS; without `Secure` it leaks over HTTP; without `SameSite` it's CSRF-prone. Set all three.

### Storing too much in the cookie

The cookie carries the claims — a huge claims set bloats every request. Keep claims minimal; look up extra data server-side if needed.

### Multi-instance key ring not shared

Cookie protection uses the Data Protection key ring; across instances the keys must be **shared** (persisted to a common store) or one instance can't decrypt another's cookies → users logged out on instance switch ([08-DataProtection.md](08-DataProtection.md)).

---

## Performance notes

Cookie authentication validates locally (decrypting with Data Protection), with no network call per request. Large claim sets inflate the cookie (chunked across several cookies above ~4 KB) and are sent on **every** request, so keep claims small or use a server-side ticket store.

## When to use / when to avoid

- **Use** cookie auth for server-rendered apps (Razor Pages, MVC, Blazor) and for SPAs served by the same backend (the BFF pattern).
- **Avoid** it for APIs consumed by third parties, mobile apps or other services. Use bearer tokens (JWT/OAuth) there ([03-JWT.md](03-JWT.md)).

---

## Summary

- **Cookie authentication** stores the user's identity in an **encrypted, signed cookie** (via Data Protection) that the browser auto-sends — the natural fit for **server-rendered web apps** (MVC/Razor Pages/Blazor Server).
- Unlike JWTs, the cookie is **opaque to the client** (encrypted), and sessions are **revocable** server-side; set `HttpOnly` (XSS), `Secure` (HTTPS), and `SameSite` (CSRF).
- Use **cookies** for same-origin browser apps; **JWT bearer** for APIs/SPAs/mobile/microservices.
- Cookies carry **CSRF risk** (auto-sent) → always use **antiforgery tokens + `SameSite`** ([09-Antiforgery.md](09-Antiforgery.md)); JWTs avoid this.
- Use sliding expiration for active users; share the **Data Protection key ring** across instances so cookies validate everywhere ([08-DataProtection.md](08-DataProtection.md)).

→ Next: [06-Authorization.md](06-Authorization.md)
