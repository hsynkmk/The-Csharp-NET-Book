# ASP.NET Core Identity in Depth

## What it is

[02-AspNetIdentity.md](02-AspNetIdentity.md) introduces users, `UserManager` and `SignInManager`. This chapter builds the flows around them: confirming an email, resetting a password, a second factor, passkeys, external sign-in, and signing a user out everywhere.

```csharp
builder.Services.AddIdentity<AppUser, IdentityRole>(options =>
    {
        options.Password.RequiredLength = 12;
        options.User.RequireUniqueEmail = true;
        options.SignIn.RequireConfirmedEmail = true;
        options.Stores.SchemaVersion = IdentitySchemaVersions.Version3;   // .NET 10+: table for passkeys
    })
    .AddEntityFrameworkStores<AppDbContext>()
    .AddDefaultTokenProviders();       // needed for reset links, confirmation links and 2FA codes
```

## Why it exists

Attackers rarely break the password hash. They use the doors around it: a reset link that works forever, an error message that tells which emails have accounts, a session that survives a password change. Identity contains the safe building blocks, but *you* connect them, and that is where mistakes happen.

If you don't need your own pages and flows, `MapIdentityApi` or an external identity provider gives you most of this ready-made.

---

## Confirmation and reset links

Both flows are the same: create a token, send it by email, check it when it comes back.

```csharp
app.MapPost("/account/forgot", async (ForgotInput input, UserManager<AppUser> users, IMailQueue mail) =>
{
    var user = await users.FindByEmailAsync(input.Email);
    if (user is not null && await users.IsEmailConfirmedAsync(user))
    {
        var token = await users.GeneratePasswordResetTokenAsync(user);
        var code = WebEncoders.Base64UrlEncode(Encoding.UTF8.GetBytes(token));   // tokens contain + and /
        await mail.EnqueueAsync(input.Email, $"https://shop.example.com/reset?user={user.Id}&code={code}");
    }
    return TypedResults.Accepted("");      // the same answer for unknown emails
});

app.MapPost("/account/reset", async Task<IResult> (ResetInput input, UserManager<AppUser> users) =>
{
    var user = await users.FindByIdAsync(input.UserId);
    if (user is null) return TypedResults.BadRequest();

    var token = Encoding.UTF8.GetString(WebEncoders.Base64UrlDecode(input.Code));
    var result = await users.ResetPasswordAsync(user, token, input.NewPassword);
    return result.Succeeded ? TypedResults.NoContent() : TypedResults.BadRequest(result.Errors);
});
```

- **The same answer for everybody.** "We don't know this email" gives attackers a list of your customers. Put the mail into a queue too: if only known emails wait for the mail server, the response *time* tells the same story. Registration has the same leak through its "email is already taken" error.
- **Build the link from configuration**, not from `Request.Host`. A forged `Host` header would otherwise send your users a real token with an attacker's domain.
- **Lifetime** is one day by default. For reset links, two hours is enough:

```csharp
builder.Services.Configure<DataProtectionTokenProviderOptions>(o => o.TokenLifespan = TimeSpan.FromHours(2));
```

The tokens aren't stored in the database. They are encrypted with Data Protection ([08-DataProtection.md](08-DataProtection.md)) and contain the user's **security stamp**. A password reset changes the stamp, so every reset link sent before stops working at once. Confirming an email doesn't change it, so a confirmation link works again until it expires. That is harmless there, but don't build one-time actions on such a token without your own check.

If links fail after a deployment or on a second server, the Data Protection keys aren't shared.

---

## The security stamp: sign out everywhere

The stamp is a random value on the user. It changes when the password, the email or a second factor changes. A copy is in the cookie, and Identity compares the two **every 30 minutes** by default. So after a password change, a stolen session can live for another half hour.

```csharp
builder.Services.Configure<SecurityStampValidatorOptions>(o =>
    o.ValidationInterval = TimeSpan.FromMinutes(5));       // more database reads, faster sign-out

await users.UpdateSecurityStampAsync(user);                // "sign out on all devices"
await signIn.RefreshSignInAsync(user);                     // keep the current browser signed in
```

Call `RefreshSignInAsync` after a user changes their own password or second factor. Otherwise they are signed out themselves a few minutes later, with no explanation. JWTs don't contain this check, so use short lifetimes there ([03-JWT.md](03-JWT.md)).

---

## Two-factor codes (TOTP)

An authenticator app and your server share a secret. Both turn the secret and the current time into a six-digit code, so nothing needs to be sent.

```csharp
me.MapPost("/2fa/setup", async (ClaimsPrincipal principal, UserManager<AppUser> users) =>
{
    var user = (await users.GetUserAsync(principal))!;
    await users.ResetAuthenticatorKeyAsync(user);
    var key = await users.GetAuthenticatorKeyAsync(user);
    var uri = $"otpauth://totp/Shop:{Uri.EscapeDataString(user.Email!)}?secret={key}&issuer=Shop&digits=6";
    return TypedResults.Ok(new { key, uri });              // show the uri as a QR code
});

me.MapPost("/2fa/enable", async Task<IResult> (
    CodeInput input, ClaimsPrincipal principal, UserManager<AppUser> users, SignInManager<AppUser> signIn) =>
{
    var user = (await users.GetUserAsync(principal))!;
    var provider = users.Options.Tokens.AuthenticatorTokenProvider;
    if (!await users.VerifyTwoFactorTokenAsync(user, provider, input.Code))
        return TypedResults.BadRequest();                  // prove that the app works before enabling it

    await users.SetTwoFactorEnabledAsync(user, true);
    var codes = await users.GenerateNewTwoFactorRecoveryCodesAsync(user, 10);
    await signIn.RefreshSignInAsync(user);
    return TypedResults.Ok(codes);                         // shown once
});
```

Draw the QR code yourself, in the browser or with a library. Don't send the `otpauth` address to a web service that makes images: it contains the secret.

Sign-in now has two steps:

```mermaid
sequenceDiagram
    participant U as User
    participant A as App
    U->>A: email + password
    A-->>U: RequiresTwoFactor (short-lived cookie: "password was correct")
    alt authenticator app
        U->>A: 6-digit code
    else phone lost
        U->>A: recovery code
    end
    A-->>U: signed in, claim amr=mfa
```

```csharp
var result = await signIn.PasswordSignInAsync(input.Email, input.Password, isPersistent: false, lockoutOnFailure: true);
if (result.RequiresTwoFactor) { /* ask for the code */ }

await signIn.TwoFactorAuthenticatorSignInAsync(input.Code, isPersistent: false, rememberClient: false);
await signIn.TwoFactorRecoveryCodeSignInAsync(input.RecoveryCode);
```

A **recovery code** works once. A **TOTP code** is accepted again as long as it is valid, because Identity doesn't remember used codes. If that matters in your app, store the last used time step per user. Codes by SMS are weaker than an app, because phone numbers can be taken over. And every typed code can be typed into a fake page, which is the problem passkeys solve.

---

## Passkeys

A passkey is a key pair. The private key stays on the user's device or in their password manager; your database has only the public key. The browser binds it to your domain, so a fake site can't use it, and there is no secret on your server to steal.

Identity supports passkeys since .NET 10. Set schema version 3, add a migration, and configure the domain:

```csharp
builder.Services.Configure<IdentityPasskeyOptions>(options =>
{
    options.ServerDomain = "shop.example.com";
    options.UserVerificationRequirement = "required";      // fingerprint, face or PIN
});
```

Registering and signing in both take two requests: get options with a random challenge, then send back what the device signed.

```csharp
// Register (signed-in user)
me.MapPost("/passkeys/options", async (ClaimsPrincipal principal, UserManager<AppUser> users, SignInManager<AppUser> signIn) =>
{
    var user = (await users.GetUserAsync(principal))!;
    var json = await signIn.MakePasskeyCreationOptionsAsync(new PasskeyUserEntity
    {
        Id = user.Id, Name = user.Email!, DisplayName = user.DisplayName ?? user.Email!
    });
    return TypedResults.Content(json, "application/json");
});

me.MapPost("/passkeys", async Task<IResult> (
    PasskeyInput input, ClaimsPrincipal principal, UserManager<AppUser> users, SignInManager<AppUser> signIn) =>
{
    var user = (await users.GetUserAsync(principal))!;
    var attestation = await signIn.PerformPasskeyAttestationAsync(input.CredentialJson);
    if (!attestation.Succeeded) return TypedResults.BadRequest();

    attestation.Passkey.Name = input.Name;                 // "Laptop", so users can recognize it later
    var result = await users.AddOrUpdatePasskeyAsync(user, attestation.Passkey);
    return result.Succeeded ? TypedResults.NoContent() : TypedResults.BadRequest(result.Errors);
});

// Sign in (nobody is signed in yet)
app.MapPost("/account/login/passkey/options", async (SignInManager<AppUser> signIn) =>
    TypedResults.Content(await signIn.MakePasskeyRequestOptionsAsync(user: null), "application/json"));

app.MapPost("/account/login/passkey", async Task<IResult> (PasskeyInput input, SignInManager<AppUser> signIn) =>
    (await signIn.PasskeySignInAsync(input.CredentialJson)).Succeeded
        ? TypedResults.NoContent()
        : TypedResults.Problem("Sign-in failed.", statusCode: 401));
```

The browser side for registration:

```js
const options = PublicKeyCredential.parseCreationOptionsFromJSON(
    await (await fetch("/account/me/passkeys/options", { method: "POST" })).json());
const credential = await navigator.credentials.create({ publicKey: options });
await fetch("/account/me/passkeys", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: "Laptop", credentialJson: JSON.stringify(credential) })
});
```

Sign-in uses `parseRequestOptionsFromJSON` and `navigator.credentials.get` in the same way. The Blazor Web App template with individual accounts contains a complete example.

Let users register more than one passkey, list them and delete them. And plan the "I lost my phone" case: if the way back in is a link by email, then the email account is the real key.

---

## External sign-in

"Sign in with Google" adds a login to a user in your own database. A user can have several.

```csharp
builder.Services.AddAuthentication().AddGoogle(options =>
{
    options.ClientId = config["Google:ClientId"]!;
    options.ClientSecret = config["Google:ClientSecret"]!;
    options.SignInScheme = IdentityConstants.ExternalScheme;
});

app.MapGet("/account/external/callback", async (SignInManager<AppUser> signIn, UserManager<AppUser> users) =>
{
    var info = await signIn.GetExternalLoginInfoAsync();
    if (info is null) return TypedResults.Redirect("/login?error=external");

    var result = await signIn.ExternalLoginSignInAsync(info.LoginProvider, info.ProviderKey, isPersistent: false);
    if (result.Succeeded) return TypedResults.Redirect("/");

    var email = info.Principal.FindFirstValue(ClaimTypes.Email);
    if (email is null || await users.FindByEmailAsync(email) is not null)
        return TypedResults.Redirect("/login?error=link");       // the account exists: sign in first, then link

    var user = new AppUser { UserName = email, Email = email };
    var created = await users.CreateAsync(user);
    if (created.Succeeded) created = await users.AddLoginAsync(user, info);
    return TypedResults.Redirect(created.Succeeded ? "/confirm-email" : "/login?error=external");
});
```

The user is identified by provider and `ProviderKey`, never by email. **Don't link an existing account only because the email matches.** Not every provider checks that the user owns the address, so somebody could register your customer's email there and sign in as them. Ask the user to sign in the old way once, then call `AddLoginAsync`.

---

## Password hashes that get stronger

Identity uses PBKDF2 with HMAC-SHA512 and 100,000 iterations by default. OWASP recommends more than 200,000. You can raise the number at any time:

```csharp
builder.Services.Configure<PasswordHasherOptions>(options => options.IterationCount = 220_000);
```

The iteration count is stored inside each hash, so old passwords continue to work. At the next successful sign-in, the hasher returns `SuccessRehashNeeded` and `UserManager` saves a new hash without the user noticing. More iterations cost CPU on *your* server for every sign-in, so measure the time and rate-limit the endpoint.

The same mechanism helps with a migration from an old system. Write an `IPasswordHasher<AppUser>` that recognizes the old format, checks it, and returns `SuccessRehashNeeded`. After some months most users have new hashes, and the rest get a reset email.

Prefer length over rules. The defaults demand digits, uppercase and symbols; a long password checked against a list of leaked ones is better. Add that check with an `IPasswordValidator<AppUser>`.

---

## Adding claims at sign-in

To put a value from your user class into `HttpContext.User`, extend the factory that creates the principal:

```csharp
public class AppClaimsFactory(
    UserManager<AppUser> users, RoleManager<IdentityRole> roles, IOptions<IdentityOptions> options)
    : UserClaimsPrincipalFactory<AppUser, IdentityRole>(users, roles, options)
{
    protected override async Task<ClaimsIdentity> GenerateClaimsAsync(AppUser user)
    {
        var identity = await base.GenerateClaimsAsync(user);
        identity.AddClaim(new Claim("display_name", user.DisplayName ?? ""));
        return identity;
    }
}

// .AddClaimsPrincipalFactory<AppClaimsFactory>()
```

The claims are a copy from the moment of signing in. A new role appears only after the next stamp check or `RefreshSignInAsync`. Keep the set small, because it travels in the cookie with every request.

---

## Common bugs

### 401 with a `Location` header instead of a redirect

Since .NET 10, cookie authentication answers API endpoints with 401 or 403 and doesn't redirect to the login page. "API endpoint" means JSON input or output, `TypedResults`, `[ApiController]` and hubs. If an endpoint should redirect, add `.AllowCookieRedirect()`; for an endpoint that isn't recognized, add `.DisableCookieRedirect()`.

### "No IUserTwoFactorTokenProvider named 'Default' is registered"

`AddDefaultTokenProviders()` is missing. With `AddIdentityCore` you also need `AddSignInManager()`.

### The token is "invalid" only for some users

The token wasn't encoded for the URL, and a `+` became a space. Use `Base64UrlEncode`.

### Lockout as a weapon

With lockout after five failures, anybody can lock out a customer by typing wrong passwords. Keep the time short (five minutes is the default) and add rate limiting by IP address.

### Different errors for "unknown user" and "wrong password"

Return one message for both. Log the difference for yourself.

---

## Summary

- Reset and confirmation tokens are encrypted, expire, and depend on the security stamp. Give the same answer whether or not the account exists.
- Changing the security stamp signs the user out everywhere, but only at the next check (30 minutes by default).
- Offer TOTP with recovery codes, and prefer passkeys: they can't be phished. Identity supports them since .NET 10.
- Identify external users by provider and key. Never link accounts by email alone.
- You can raise the hash iterations at any time. Old hashes are upgraded at the next sign-in.

→ Next: [04-Cryptography.md](../14-BCL/04-Cryptography.md)
