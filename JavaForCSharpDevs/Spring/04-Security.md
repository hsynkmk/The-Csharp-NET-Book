# Spring 04 — Spring Security

> Maps to [Security-Auth](../../18-Study/19-Security-Auth.md). Authentication/authorization run through a **servlet filter chain** configured as a `SecurityFilterChain` bean — different shape from ASP.NET Core's auth middleware + policies.

---

## ⚡ TL;DR

1. **Security is a filter chain.** Spring Security inserts a chain of servlet filters before your controllers; you configure it by declaring a **`SecurityFilterChain` bean** (the modern, component-based replacement for `WebSecurityConfigurerAdapter`).
2. **Authn vs authz are still distinct:** authentication establishes the `Authentication`/principal; authorization checks authorities/roles — same concepts as ASP.NET Core.
3. **JWT / OAuth2 resource server** is built in: `oauth2ResourceServer().jwt()` validates bearer tokens (≈ `AddJwtBearer`).
4. **Method security** (`@PreAuthorize("hasRole('ADMIN')")`) ≈ `[Authorize(Policy=...)]` / policy-based authorization.
5. **CSRF is ON by default** (for browser/session flows) — you typically disable it for stateless JWT APIs, exactly as you would in ASP.NET Core.

---

## ASP.NET Core → Spring Security mapping

| ASP.NET Core | Spring Security |
|---|---|
| `AddAuthentication().AddJwtBearer()` | `http.oauth2ResourceServer(o -> o.jwt(...))` |
| `AddAuthorization(policies)` | `http.authorizeHttpRequests(...)` + method security |
| auth middleware (`UseAuthentication`) | the security `Filter` chain (auto-inserted) |
| `[Authorize]` | `@PreAuthorize` / request matchers |
| `[Authorize(Roles="Admin")]` | `@PreAuthorize("hasRole('ADMIN')")` |
| `[Authorize(Policy="X")]` | `@PreAuthorize("hasAuthority('X')")` / custom |
| `[AllowAnonymous]` | `.requestMatchers(...).permitAll()` |
| `ClaimsPrincipal` / `User` | `Authentication` / `SecurityContextHolder` |
| `IAuthorizationHandler` | `AuthorizationManager` / SpEL expressions |
| `UserManager`/`SignInManager` (Identity) | `UserDetailsService` + `PasswordEncoder` |
| antiforgery / CSRF | CSRF token repository (on by default) |
| CORS policy | `http.cors(...)` + `CorsConfigurationSource` |

---

## ✅ Same as C#

- Authentication vs authorization separation; principals, roles, claims/authorities.
- JWT bearer validation, OAuth2/OIDC login, password hashing.
- Declarative endpoint protection + programmatic checks.
- CSRF protection for cookie/session flows; CORS configuration.

---

## 🔀 Key differences

### 1. Configuring the filter chain (stateless JWT API)

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**", "/actuator/health").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))  // validate JWT
            .csrf(csrf -> csrf.disable())                    // stateless API: no CSRF
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        return http.build();
    }
}
```

```csharp
// ASP.NET Core equivalent
builder.Services.AddAuthentication().AddJwtBearer();
builder.Services.AddAuthorization(o => o.AddPolicy("Admin", p => p.RequireRole("ADMIN")));
app.UseAuthentication(); app.UseAuthorization();
```

You return a bean instead of calling `Use*` in order — the chain assembly is declarative.
`application.yml` points at the issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com/
```

### 2. Method-level authorization

```java
@EnableMethodSecurity              // turn on @PreAuthorize/@PostAuthorize
@Configuration
class MethodSecurityConfig {}

@Service
public class AccountService {

    @PreAuthorize("hasRole('ADMIN')")
    public void closeAccount(Long id) { ... }

    @PreAuthorize("#userId == authentication.name or hasRole('ADMIN')")   // SpEL on args
    public Account get(String userId) { ... }

    @PostAuthorize("returnObject.owner == authentication.name")
    public Document load(Long id) { ... }
}
```

SpEL expressions give you the flexibility of ASP.NET policy handlers inline. `hasRole('ADMIN')`
expects an authority named `ROLE_ADMIN` (the `ROLE_` prefix is added automatically).

### 3. Accessing the current principal

```java
// inject it
@GetMapping("/me")
public String me(Authentication auth) { return auth.getName(); }

// or from anywhere
Authentication auth = SecurityContextHolder.getContext().getAuthentication();

// JWT claims
@GetMapping("/claims")
public Map<String,Object> claims(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getClaims();      // like reading ClaimsPrincipal
}
```

`SecurityContextHolder` ≈ `HttpContext.User`; `@AuthenticationPrincipal` injects the typed
principal (≈ `ClaimsPrincipal`).

### 4. Form/username-password login (session-based)

```java
@Bean
UserDetailsService users(PasswordEncoder encoder) {
    var user = User.withUsername("jo").password(encoder.encode("pw")).roles("USER").build();
    return new InMemoryUserDetailsManager(user);
}

@Bean
PasswordEncoder passwordEncoder() { return new BCryptPasswordEncoder(); }   // never store plaintext
```

`UserDetailsService` + `PasswordEncoder` ≈ ASP.NET Identity's `UserManager`/hasher. For real
apps back `UserDetailsService` with your database (a JPA repository, see [03-SpringData-JPA](03-SpringData-JPA.md)).

### 5. Mapping JWT scopes/roles to authorities

```java
@Bean
JwtAuthenticationConverter jwtConverter() {
    var roles = new JwtGrantedAuthoritiesConverter();
    roles.setAuthoritiesClaimName("roles");          // read roles from a custom claim
    roles.setAuthorityPrefix("ROLE_");
    var conv = new JwtAuthenticationConverter();
    conv.setJwtGrantedAuthoritiesConverter(roles);
    return conv;
}
```

By default Spring maps the `scope`/`scp` claim to `SCOPE_*` authorities — customize to read
your role claim, the analog of configuring claim/role mapping in `JwtBearerOptions`.

---

## 🪤 Traps for C# developers

- **CSRF is on by default** — a stateless JWT API will reject POST/PUT until you disable CSRF; cookie/session apps should keep it.
- **`hasRole('ADMIN')` ↔ authority `ROLE_ADMIN`** — the `ROLE_` prefix is implicit in `hasRole` but explicit in the authority; mismatches cause silent 403s.
- **Method security needs `@EnableMethodSecurity`** — `@PreAuthorize` is ignored without it.
- **Proxy-based `@PreAuthorize`** has the same self-invocation gotcha as `@Transactional` (see [03-SpringData-JPA](03-SpringData-JPA.md)).
- **Order of request matchers matters** — first match wins; put specific rules before `anyRequest()`.
- **`WebSecurityConfigurerAdapter` is removed** — old tutorials extend it; modern Spring Security (6+) uses the `SecurityFilterChain` bean (component) style.
- **Returning 401 vs 403** — unauthenticated = 401, authenticated-but-forbidden = 403; misconfiguration often flips these.
- **Never store/log raw passwords or tokens** — use `BCrypt`/`Argon2`; same as C#.

---

## 🎯 Idiom shift

- Configure security by declaring a **`SecurityFilterChain` bean** with `authorizeHttpRequests(...)`.
- Use **`oauth2ResourceServer().jwt()`** for token APIs; set the issuer in `application.yml`.
- Protect methods with **`@PreAuthorize` + SpEL** (after `@EnableMethodSecurity`).
- Read the user via **`Authentication`/`@AuthenticationPrincipal`/`SecurityContextHolder`**.
- **Disable CSRF** for stateless JWT APIs; keep it for browser/session flows; always hash passwords.

→ Next: [05-Caching-Resilience-Http.md](05-Caching-Resilience-Http.md)
