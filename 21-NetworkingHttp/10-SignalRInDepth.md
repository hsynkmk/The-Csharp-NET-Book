# SignalR in Depth

## What it is

[08-SignalR.md](08-SignalR.md) covers hubs, groups, typed clients and scale-out. This chapter covers what you need next in a real app: sending from outside a hub, signing users in, streaming, surviving short disconnects, limits and tests.

The example is an online shop that tells customers when their order changes:

```csharp
public interface IOrderClient
{
    Task OrderChanged(string orderId, string status);
    Task<bool> Confirm(string question);
}

[Authorize]
public class OrderHub : Hub<IOrderClient>;

builder.Services.AddSignalR();
app.MapHub<OrderHub>("/hubs/orders");
```

## Why it exists

The chat demo fits in ten lines because every message starts in the hub. In a business app, most messages start somewhere else: in an endpoint, a message handler or a background job. And connections live for hours, longer than access tokens, Wi-Fi sessions and deployments.

---

## Sending from outside a hub

Inject `IHubContext<THub, TClient>`. It works in endpoints, background services and message consumers.

```csharp
app.MapPost("/orders/{id}/ship", async (
    string id, ShopDb db, IHubContext<OrderHub, IOrderClient> hub) =>
{
    var order = await db.Orders.FindAsync(id);
    if (order is null) return Results.NotFound();

    order.Status = "Shipped";
    await db.SaveChangesAsync();                                    // first the truth
    await hub.Clients.User(order.CustomerId).OrderChanged(id, "Shipped");   // then the news
    return Results.NoContent();
});
```

Don't create a hub yourself (`new OrderHub()`) and don't keep `Clients` from a hub in a field. SignalR makes a new hub object for every call, so state in hub fields is lost, and there is no `Caller` outside a hub call.

**A push is not a delivery guarantee.** If the customer is offline, nobody receives the message and nothing is stored. So save the state first, treat the push as a hint, and let the client load the current state when it connects:

```js
connection.onreconnected(() => reloadOrders());
await connection.start();
await reloadOrders();
```

---

## Who is the user?

`Clients.User(id)` reaches all connections of a user: both browser tabs and the phone. By default the ID comes from the `ClaimTypes.NameIdentifier` claim. If your tokens keep their original names (`MapInboundClaims = false`), say so:

```csharp
public class SubUserIdProvider : IUserIdProvider
{
    public string? GetUserId(HubConnectionContext connection) => connection.User.FindFirst("sub")?.Value;
}

builder.Services.AddSingleton<IUserIdProvider, SubUserIdProvider>();
```

Without it, `Clients.User(...)` sends to nobody, and no error tells you.

Cookies work without extra code when the page and the hub share a site. **Bearer tokens** need one step, because a browser can't set headers on a WebSocket. The JavaScript client puts the token into the query string instead, and the server must read it there:

```csharp
builder.Services.AddAuthentication().AddJwtBearer(options =>
{
    options.Events = new JwtBearerEvents
    {
        OnMessageReceived = context =>
        {
            var token = context.Request.Query["access_token"];
            if (!string.IsNullOrEmpty(token) && context.HttpContext.Request.Path.StartsWithSegments("/hubs"))
                context.Token = token;
            return Task.CompletedTask;
        }
    };
});
```

Limit this to the hub path, as above. URLs end up in access logs, so remove `access_token` from the logs of your proxy and your app.

`[Authorize]` works on the hub and on single methods. A hub method is an endpoint like any other: check that the user owns the order before you add them to its group.

---

## Tokens that expire while connected

The server checks the token when the connection starts. By default it doesn't look again, so a user who was blocked an hour ago still gets messages. Close the connection when the token expires:

```csharp
app.MapHub<OrderHub>("/hubs/orders", options =>
{
    options.CloseOnAuthenticationExpiration = true;
    options.EnableAuthenticationRefresh = true;      // .NET 11+
});
```

Up to .NET 10, the client then had to reconnect with a new token and could miss messages in between. **Since .NET 11** the client can replace the token on the open connection. The .NET client does this automatically, five minutes before the end or, for very short tokens, earlier. In JavaScript you call `.withAuthenticationRefresh()` on the builder. Both ask your token callback for a new token.

The refresh is a `POST` to `/hubs/orders/refresh`, so a proxy must let that path through. The new token has to belong to the same user.

---

## Streaming

A normal hub method returns one result. Return `IAsyncEnumerable<T>` to send items as they become ready:

```csharp
public async IAsyncEnumerable<int> ImportProgress(
    string importId, [EnumeratorCancellation] CancellationToken ct)
{
    await foreach (var percent in _imports.WatchAsync(importId, ct))
        yield return percent;
}
```

```js
connection.stream("ImportProgress", id).subscribe({
    next: percent => showProgress(percent),
    complete: () => showDone(),
    error: e => showError(e)
});
```

The token is cancelled when the client unsubscribes or disconnects. It also works in the other direction. A parameter of type `IAsyncEnumerable<T>` receives a stream from the client:

```csharp
public async Task<int> Upload(IAsyncEnumerable<string> lines)
{
    var count = 0;
    await foreach (var line in lines) count++;
    return count;
}
```

Use streaming for progress, live values and log lines. For files, use a normal HTTP upload.

---

## Asking the client a question

The server can call a client method and wait for its answer (.NET 7+). The interface method returns `Task<T>`:

```csharp
bool confirmed = await hub.Clients.Client(connectionId).Confirm("Cancel order 42?");
```

This works for one connection only, not for groups or users. The client may be closed or its user at lunch, so set a time limit: with `Clients.Client(id).InvokeAsync<bool>("Confirm", question, cancellationToken)` on an untyped hub context you can pass a token. For anything important, prefer a normal request from the client later.

---

## Short disconnects

There are two levels, and you usually want both:

```js
const connection = new signalR.HubConnectionBuilder()
    .withUrl("/hubs/orders", { accessTokenFactory: getToken })
    .withAutomaticReconnect()
    .withStatefulReconnect()
    .build();
```

```mermaid
flowchart TD
    D[Network drops] --> S{Stateful reconnect<br/>works?}
    S -->|yes| K["Same connection ID,<br/>groups kept,<br/>buffered messages arrive"]
    S -->|no| A{Automatic reconnect<br/>works?}
    A -->|yes| N["New connection ID:<br/>join groups again,<br/>reload state"]
    A -->|no| C["Closed: tell the user,<br/>start again yourself"]
```

**Stateful reconnect** (.NET 8+) keeps the connection's identity through a short break, such as a change from Wi-Fi to mobile. Both sides keep a small buffer (100,000 bytes by default) and send again what the other side missed. The server must allow it with `options.AllowStatefulReconnects = true` in `MapHub`. The state lives in one server's memory, so it doesn't survive a restart or a deployment.

**Automatic reconnect** starts a new connection. By default it tries four times, after 0, 2, 10 and 30 seconds, and then gives up. Pass your own list of delays for an app that stays open all day, and add some randomness so that 10,000 clients don't return in the same second after a deployment. It doesn't cover the *first* `start()`; retry that yourself.

---

## Errors and cross-cutting code

An exception in a hub method reaches the client as "An unexpected error occurred". That hides internal details on purpose. For a message the user should see, throw a `HubException`:

```csharp
throw new HubException("Order 42 is already paid.");
```

**Hub filters** are the middleware of hubs. They wrap every call:

```csharp
public class TimingFilter(ILogger<TimingFilter> logger) : IHubFilter
{
    public async ValueTask<object?> InvokeMethodAsync(
        HubInvocationContext context, Func<HubInvocationContext, ValueTask<object?>> next)
    {
        var start = Stopwatch.GetTimestamp();
        try { return await next(context); }
        finally
        {
            logger.LogInformation("{Method} took {Elapsed} ms",
                context.HubMethodName, Stopwatch.GetElapsedTime(start).TotalMilliseconds);
        }
    }
}

builder.Services.AddSignalR(options => options.AddFilter<TimingFilter>());
```

HTTP middleware runs only once per connection, not once per message. So rate limiting and logging per message belong in a filter.

---

## Limits

| Setting | Default | What to know |
|---|---|---|
| `MaximumReceiveMessageSize` | 32 KB | A larger message closes the **whole connection**. Raise it for one hub, not for all, or send a URL instead |
| `MaximumParallelInvocationsPerClient` | 1 | Calls from one client wait for each other. Streams don't count |
| `KeepAliveInterval` / `ClientTimeoutInterval` | 15 s / 30 s | Keep the timeout at twice the interval. A proxy with a shorter idle timeout cuts quiet connections |
| `EnableDetailedErrors` | `false` | Only for development |

**MessagePack** is a binary format with smaller messages than JSON. Add `AddMessagePackProtocol()` on the server and in the client. Both formats work side by side, so you can switch clients one by one. Property names become case-sensitive for JavaScript clients, which is the usual surprise. Measure first: for small messages the difference is small.

---

## Testing

Hub logic that lives in services needs no hub test. To test the connection itself, use the real client against a test server:

```csharp
[Fact]
public async Task Customer_is_told_when_the_order_ships()
{
    await using var factory = new WebApplicationFactory<Program>();
    var server = factory.Server;

    await using var connection = new HubConnectionBuilder()
        .WithUrl(new Uri(server.BaseAddress, "/hubs/orders"), options =>
        {
            options.HttpMessageHandlerFactory = _ => server.CreateHandler();
            options.Transports = HttpTransportType.LongPolling;       // the simplest over TestServer
            options.AccessTokenProvider = () => Task.FromResult<string?>(TestTokens.For("anna"));
        })
        .Build();

    var received = new TaskCompletionSource<string>();
    connection.On<string, string>("OrderChanged", (id, status) => received.TrySetResult(status));
    await connection.StartAsync();

    await factory.CreateClient().PostAsync("/orders/42/ship", null);

    Assert.Equal("Shipped", await received.Task.WaitAsync(TimeSpan.FromSeconds(5)));
}
```

`WaitAsync` matters: without it, a message that never arrives makes the test hang instead of fail.

---

## Common bugs

### `Clients.User` reaches nobody

The user ID is null because the expected claim is missing. Log `Context.UserIdentifier` in `OnConnectedAsync`, and register an `IUserIdProvider`.

### Pushing before the transaction commits

The client gets "Shipped", reloads the order and still sees "Paid". Send after `SaveChangesAsync` and after the commit. If the push must not be lost in a crash, send it from an outbox ([Ch24 §07](../24-Messaging/07-Patterns.md)).

### Slow work inside a hub method

One client's calls run one after another, so a ten-second method blocks that client's next call. Put the work in a queue and push the result when it is ready.

### Groups are gone after a reconnect

A new connection isn't in any group. Join the groups again in `OnConnectedAsync`, from data on the server, instead of trusting the client to remember.

### Groups used as access control

A group is only a list of connections. The check belongs in the method that adds a user to it.

---

## Summary

- Send from anywhere with `IHubContext<THub, TClient>`. Save first, push second, and let clients reload the state after they connect.
- `Clients.User` depends on one claim; define it with `IUserIdProvider`. Browser WebSockets send the token in the query string.
- Close connections when tokens expire. Since .NET 11, clients can renew the token without reconnecting.
- Stateful reconnect hides short breaks. Automatic reconnect creates a new connection, so join groups and reload.
- A message over 32 KB closes the connection. Send IDs and links, not files.

→ Next: [03-Pipelines.md](../15-IO/03-Pipelines.md)
