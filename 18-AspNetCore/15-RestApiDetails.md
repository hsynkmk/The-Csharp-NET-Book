# REST API Details

## What it is

Routing, binding and validation give you an endpoint that works. This chapter covers the HTTP details that make an API pleasant and safe for its clients: the right status code, paging that stays fast, updates that don't overwrite each other, partial updates, and requests that can be retried.

```csharp
app.MapPost("/products", async (ProductInput input, ShopDb db) =>
{
    var product = new Product { Name = input.Name, Price = input.Price };
    db.Products.Add(product);
    await db.SaveChangesAsync();
    return TypedResults.Created($"/products/{product.Id}", product);   // 201 + Location header
});
```

## Why it exists

HTTP already has answers for most API problems. "Did somebody change this since I read it?" is `If-Match`. "Has this changed at all?" is `If-None-Match`. An API that uses them works with every HTTP client, cache and proxy. An API that invents its own rules needs its own documentation and its own bugs.

---

## Methods and status codes

Two properties decide what a client may do with a method:

- **Safe**: it only reads. Clients, caches and crawlers may call it at any time.
- **Idempotent**: sending it twice leaves the server in the same state as sending it once. So it can be retried after a timeout.

| Method | Safe | Idempotent | Typical success |
|---|---|---|---|
| `GET` | yes | yes | 200 with the resource |
| `POST` | no | **no** | 201 with `Location`, or 202 for work that runs later |
| `PUT` | no | yes | 204, or 201 if it created the resource |
| `PATCH` | no | not guaranteed | 200 or 204 |
| `DELETE` | no | yes | 204 |

`DELETE` is idempotent even if the second call returns 404: the state on the server is the same.

The errors clients can act on:

| Code | Meaning for the client |
|---|---|
| 400 | The request is wrong. Fix it, don't retry it |
| 401 / 403 | Sign in / you may not do this |
| 404 | It isn't there (or you may not know that it is) |
| 409 | It conflicts with the current state, for example a name that is taken |
| 412 | Your version is old: read again, then decide |
| 415 | Wrong `Content-Type` |
| 429 / 503 | Try later, see `Retry-After` |

Return errors as Problem Details ([12-ProblemDetails.md](12-ProblemDetails.md)), and never return 200 with an error in the body. Clients, monitoring and caches all read the status code first.

**Long work** gets its own pattern. Answer `202 Accepted` with a `Location` that points to a status resource, and let the client ask there:

```csharp
app.MapPost("/reports", (ReportInput input, ReportQueue queue) =>
{
    var id = queue.Enqueue(input);
    return TypedResults.Accepted($"/reports/{id}/status");
});
```

---

## Paging

Every list endpoint needs a limit from the first day. Adding one later breaks clients that expected everything.

**Offset paging** (`?page=3&size=20`) is easy and allows "go to page 7". It has two problems. The database reads and throws away all skipped rows, so page 5,000 is slow. And if a row is inserted while someone is paging, they see one item twice.

**Keyset paging**, also called cursor paging, continues *after the last item seen*. It needs a sort order without ties, so add the ID as the last sort column.

```csharp
app.MapGet("/products", async Task<Results<Ok<Page<ProductDto>>, ValidationProblem>> (
    ShopDb db, string? cursor, int limit = 20) =>
{
    limit = Math.Clamp(limit, 1, 100);
    var query = db.Products.AsNoTracking();

    if (cursor is not null)
    {
        if (!Cursor.TryDecode(cursor, out var after))
            return TypedResults.ValidationProblem(
                new Dictionary<string, string[]> { ["cursor"] = ["The cursor is not valid."] });

        query = query.Where(p => p.Price > after.Price
                              || (p.Price == after.Price && p.Id > after.Id));
    }

    var rows = await query
        .OrderBy(p => p.Price).ThenBy(p => p.Id)
        .Take(limit + 1)                                   // one extra: is there a next page?
        .Select(p => new ProductDto(p.Id, p.Name, p.Price))
        .ToListAsync();

    string? next = null;
    if (rows.Count > limit)
    {
        rows.RemoveAt(limit);
        next = new Cursor(rows[^1].Price, rows[^1].Id).Encode();
    }
    return TypedResults.Ok(new Page<ProductDto>(rows, next));
});

public record Page<T>(IReadOnlyList<T> Items, string? Next);

public record Cursor(decimal Price, int Id)
{
    public string Encode() => Base64Url.EncodeToString(JsonSerializer.SerializeToUtf8Bytes(this));

    public static bool TryDecode(string text, out Cursor cursor)
    {
        cursor = default!;
        try
        {
            cursor = JsonSerializer.Deserialize<Cursor>(Base64Url.DecodeFromChars(text))!;
            return cursor is not null;
        }
        catch (Exception e) when (e is FormatException or JsonException) { return false; }
    }
}
```

The encoding is not a secret. It tells clients "don't build this yourself", which leaves you free to change the sort columns later. Give the query an index on `(Price, Id)`, or keyset paging is no faster than offset paging.

Leave out the total count unless the UI needs it. `COUNT(*)` with the same filter is often slower than the page itself.

---

## ETags: skip the download, detect the conflict

An **ETag** is a version label for a resource. The server sends it with the resource; the client sends it back in one of two headers.

```mermaid
sequenceDiagram
    participant A as Anna
    participant S as API
    participant B as Ben
    A->>S: GET /products/1
    S-->>A: 200, ETag "1"
    B->>S: GET /products/1
    S-->>B: 200, ETag "1"
    A->>S: PUT /products/1, If-Match "1"
    S-->>A: 204, ETag "2"
    B->>S: PUT /products/1, If-Match "1"
    S-->>B: 412 Precondition Failed
    Note over B: Ben reads again<br/>and sees Anna's change
```

**`If-None-Match` on a read** means "send it only if it changed". The answer is `304 Not Modified` without a body:

```csharp
app.MapGet("/products/{id:int}", async Task<IResult> (int id, ShopDb db, HttpContext http) =>
{
    var product = await db.Products.FindAsync(id);
    if (product is null) return TypedResults.NotFound();

    var etag = new EntityTagHeaderValue($"\"{product.Version}\"");   // the quotes are part of the value
    http.Response.GetTypedHeaders().ETag = etag;

    if (http.Request.GetTypedHeaders().IfNoneMatch.Any(t => t.Compare(etag, useStrongComparison: false)))
        return TypedResults.StatusCode(StatusCodes.Status304NotModified);

    return TypedResults.Ok(product);
});
```

This saves bandwidth, not the database call. To save that too, add output caching: when the cached response has an ETag, it answers 304 without running your endpoint ([Ch20 §06](../20-DataAndCaching/06-OutputCaching.md)).

**`If-Match` on a write** means "do it only if nobody changed it":

```csharp
app.MapPut("/products/{id:int}", async Task<IResult> (int id, ProductInput input, ShopDb db, HttpContext http) =>
{
    var ifMatch = http.Request.GetTypedHeaders().IfMatch;
    if (ifMatch.Count == 0)
        return TypedResults.Problem("Send If-Match with the ETag you read.", statusCode: 428);

    var product = await db.Products.FindAsync(id);
    if (product is null) return TypedResults.NotFound();

    var current = new EntityTagHeaderValue($"\"{product.Version}\"");
    if (!ifMatch.Any(t => t.Compare(current, useStrongComparison: true)))
        return TypedResults.Problem("The product was changed by someone else.", statusCode: 412);

    product.Name = input.Name;
    product.Price = input.Price;
    product.Version++;                       // mapped with IsConcurrencyToken()

    try { await db.SaveChangesAsync(); }
    catch (DbUpdateConcurrencyException)     // changed between our read and our write
    {
        return TypedResults.Problem("The product was changed by someone else.", statusCode: 412);
    }

    http.Response.GetTypedHeaders().ETag = new EntityTagHeaderValue($"\"{product.Version}\"");
    return TypedResults.NoContent();
});
```

Both checks are needed. The first compares with what the client saw. The second, the concurrency token ([Ch19 §07](../19-EFCore/07-Concurrency.md)), closes the gap between `FindAsync` and `SaveChangesAsync`. `EntityTagHeaderValue` here comes from `Microsoft.Net.Http.Headers`.

---

## PATCH: two formats

`PUT` replaces the whole resource. `PATCH` changes a part of it. The `Content-Type` says how to read the body.

**Merge patch** (`application/merge-patch+json`, RFC 7396) looks like the resource, with only the changed fields. `null` means "remove".

```json
{ "price": 19.99, "description": null }
```

The trap is that a normal DTO can't tell "`description` is `null`" from "`description` was not sent". Bind to a `JsonObject` and ask which properties are present:

```csharp
app.MapPatch("/products/{id:int}", async Task<IResult> (int id, JsonObject patch, ShopDb db) =>
{
    var product = await db.Products.FindAsync(id);
    if (product is null) return TypedResults.NotFound();

    if (patch.TryGetPropertyValue("description", out var description))
        product.Description = description?.GetValue<string>();   // null clears it

    await db.SaveChangesAsync();
    return TypedResults.Ok(product);
}).Accepts<JsonObject>("application/merge-patch+json");
```

`GetValue<string>()` throws if the client sends a number there. Check the value kind first in a public API, so a wrong type becomes a 400.

**JSON Patch** (`application/json-patch+json`, RFC 6902) is a list of operations. It can change one item of an array and can `test` a value first.

```json
[
  { "op": "test",    "path": "/price", "value": 24.99 },
  { "op": "replace", "path": "/price", "value": 19.99 }
]
```

Since .NET 10 there is a package based on `System.Text.Json`: `Microsoft.AspNetCore.JsonPatch.SystemTextJson`. The older `Microsoft.AspNetCore.JsonPatch` needs Newtonsoft.Json.

```csharp
app.MapPatch("/products/{id:int}", async Task<IResult> (int id, JsonPatchDocument<ProductInput> patch, ShopDb db) =>
{
    if (patch.Operations.Count > 20) return TypedResults.BadRequest();

    var product = await db.Products.FindAsync(id);
    if (product is null) return TypedResults.NotFound();

    var input = new ProductInput { Name = product.Name, Price = product.Price };   // a copy
    var errors = new Dictionary<string, string[]>();
    patch.ApplyTo(input, e => errors[e.Operation.path ?? ""] = [e.ErrorMessage]);

    if (input.Price < 0) errors["price"] = ["Must not be negative."];              // validate the result
    if (errors.Count > 0) return TypedResults.ValidationProblem(errors);

    product.Name = input.Name;
    product.Price = input.Price;
    await db.SaveChangesAsync();
    return TypedResults.NoContent();
});
```

Patch a small input type, **never the entity**. The client chooses the path, so patching the entity lets anyone send `{"op":"replace","path":"/isAdmin","value":true}`. The copy also protects you when operation 3 of 5 fails: `ApplyTo` changes the object in place and doesn't undo the first two. Limit the number of operations too, because `copy` can multiply large objects in memory.

For most APIs, merge patch or a purpose-made endpoint such as `POST /orders/42/cancel` is enough. A named action is also easier to authorize and to log than a general patch.

---

## Idempotency keys for `POST`

A client sends an order and the connection drops. Did it work? Retrying may order twice; not retrying may order nothing. With an **idempotency key**, a unique value the client creates once per *action*, the server can recognize the retry.

```csharp
app.MapPost("/orders", async Task<IResult> (
    [FromHeader(Name = "Idempotency-Key")] string? key, OrderInput input, ShopDb db, CancellationToken ct) =>
{
    if (string.IsNullOrWhiteSpace(key) || key.Length > 100)
        return TypedResults.Problem("Send an Idempotency-Key header.", statusCode: 400);

    var hash = Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(input)));
    var order = new Order { Id = Guid.CreateVersion7(), ProductId = input.ProductId, Quantity = input.Quantity };

    db.Orders.Add(order);
    db.IdempotencyKeys.Add(new IdempotencyKey
    {
        Key = key, RequestHash = hash, OrderId = order.Id, CreatedAt = DateTime.UtcNow   // Key is the primary key
    });

    try
    {
        await db.SaveChangesAsync(ct);                  // the order and the key: one transaction
    }
    catch (DbUpdateException)                           // the key exists: this is a retry
    {
        db.ChangeTracker.Clear();
        var earlier = await db.IdempotencyKeys.FindAsync([key], ct);
        if (earlier is null) throw;                     // it failed for another reason
        if (earlier.RequestHash != hash)
            return TypedResults.Problem("This key was used for another request.", statusCode: 422);
        order = await db.Orders.SingleAsync(o => o.Id == earlier.OrderId, ct);
    }
    return TypedResults.Created($"/orders/{order.Id}", order);
});
```

Five parallel requests with the same key create one order, and all five get the same 201. Three details matter:

- **The database decides**, through the primary key. "Check if the key exists, then insert" lets two parallel retries both pass the check.
- **The key and the order are saved together.** If they weren't, a crash between the two would lose one of them.
- **Keys belong to a user.** In a real API, make the primary key `(UserId, Key)`, so nobody can read another customer's order by guessing a key. Delete keys after a day or so.

If the work calls another system, such as a payment provider, pass a key on to it as well. See [Ch22 §04](../22-Resilience/04-Retry.md) for the client side.

---

## Pushing updates with Server-Sent Events

When the server has news and the client only listens, a long-lived HTTP response is enough. Browsers read it with `EventSource`, which reconnects by itself. Since .NET 10 there is a result type for it:

```csharp
app.MapGet("/stock", (StockFeed feed, CancellationToken ct) =>
    TypedResults.ServerSentEvents(feed.WatchAsync(ct), eventType: "stock"));   // any IAsyncEnumerable<T>
```

```js
const source = new EventSource("/stock");
source.addEventListener("stock", e => render(JSON.parse(e.data)));
```

Return `IAsyncEnumerable<SseItem<T>>` instead if you want to set an `EventId`. After a reconnect the browser sends the last ID in the `Last-Event-ID` header, so you can continue from there. Use SignalR when the client also talks back, or when you need groups and scale-out ([Ch21 §08](../21-NetworkingHttp/08-SignalR.md)).

---

## Links in responses (HATEOAS)

The strict definition of REST wants responses to contain links to the possible next steps:

```json
{ "id": 42, "status": "Paid", "links": { "self": "/orders/42", "refund": "/orders/42/refund" } }
```

The useful part is that the server decides what is allowed: no `refund` link, no refund button. Few public APIs go further, because most clients are written against documentation and not against links. Use links where they carry a decision (`next` for paging, allowed actions) and skip them elsewhere. Build them with `LinkGenerator`, not by joining strings, so they survive a route change.

---

## Common bugs

### Paging without a stable order

`OrderBy(p => p.Price)` alone leaves products with the same price in any order, so items appear twice or never. Always end with a unique column.

### Weak check on `If-Match`

`If-Match` needs the strong comparison. An ETag that starts with `W/` is weak and must never match there.

### ETag made from the wrong thing

A timestamp with a resolution of one second misses two changes in the same second. Use a version number or the database's row version.

### Entities as contracts

Returning EF entities makes every column part of your public API, including the ones you add next year. Return DTOs.

### A new idempotency key for each attempt

The key identifies the action, not the HTTP call. Create it when the user presses the button, and reuse it for every retry.

---

## Summary

- Use the status code that tells the client what to do next. `201` with `Location` for new resources, `202` for work that runs later, Problem Details for every error.
- Limit every list. Keyset paging stays fast and doesn't repeat rows, but needs a unique last sort column and a matching index.
- ETags do two jobs: `If-None-Match` saves a download (304), and `If-Match` stops lost updates (412).
- Merge patch is simple; JSON Patch is precise. Apply either to an input model, never to an entity.
- `POST` isn't safe to retry until you add an idempotency key, stored in the same transaction as the result.

→ Next: [16-CorsProxiesHeaders.md](16-CorsProxiesHeaders.md)
