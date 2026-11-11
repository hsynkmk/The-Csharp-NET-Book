# Azure Blob Storage

## What it is

**Azure Blob Storage** is Azure's massively-scalable object store — for files, images, backups, logs, video, and any unstructured data. It's organized as **storage account → container → blob**, and accessed via `Azure.Storage.Blobs` following the standard SDK pattern ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)). Blobs are the go-to for "store a file in the cloud": user uploads, document storage, static assets, data lakes. Key concerns are **uploading/downloading efficiently** (streaming, not buffering), **access control** (managed identity + RBAC, or SAS tokens for delegated access), and **cost tiers**.

```csharp
builder.Services.AddAzureClients(c =>
    c.AddBlobServiceClient(new Uri("https://myaccount.blob.core.windows.net"))
     .UseCredential(new DefaultAzureCredential()));        // keyless

// Upload:
var container = blobService.GetBlobContainerClient("documents");
await container.CreateIfNotExistsAsync();
var blob = container.GetBlobClient("report.pdf");
await blob.UploadAsync(stream, overwrite: true);
```

## Why it exists

Applications need somewhere to put **files and large unstructured data** (uploads, images, exports, backups, logs, ML artifacts) that a relational database handles badly and expensively. Blob Storage is Azure's massively scalable, cheap object store, with tiers for hot and archival data, built-in redundancy, and HTTP access that scales without your servers in the path.

---

## The hierarchy

```
Storage Account  (myaccount)
  └── Container   (documents)        — like a top-level folder; access scope
        └── Blob  (2026/report.pdf)  — the object (the "/" is just a name convention, not real folders)
```

- **Account** — the storage namespace (with an endpoint and access config).
- **Container** — a grouping with its own access level; the unit of RBAC/SAS scope.
- **Blob** — the actual object. There are three types: **Block blobs** (the common case — files, streamed in blocks), **Append blobs** (append-only, for logs), and **Page blobs** (random-access, for VM disks).

The "folders" in a blob name (`2026/report.pdf`) are **virtual** — blob storage is flat; the path is part of the name, and you list "by prefix" to simulate folders.

---

## Uploading and downloading — stream, don't buffer

The performance rule: **stream** large blobs rather than loading them fully into memory ([Ch15 §01](../15-IO/01-FileSystem.md)). The SDK uploads/downloads in chunks:

```csharp
// Stream an upload (e.g., from an HTTP request body) — doesn't buffer the whole file in memory:
await blob.UploadAsync(requestStream, new BlobUploadOptions {
    HttpHeaders = new BlobHttpHeaders { ContentType = "application/pdf" }
});

// Stream a download to a response:
await blob.DownloadToAsync(responseStream);

// Open a readable stream for processing:
await using var stream = await blob.OpenReadAsync();
```

For large files the SDK handles **parallel block upload/download** automatically. Avoid `UploadAsync(BinaryData)` of a multi-GB file held in memory — stream it. This matters for both memory ([Ch09 §02](../09-MemoryPerformance/02-GarbageCollection.md)) and throughput.

---

## Access control: managed identity vs SAS

Two ways to grant access:

- **Managed identity + RBAC** ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)) — your *app* accesses the account with no keys, governed by roles ("Storage Blob Data Contributor"). The default for app-to-storage access.
- **SAS (Shared Access Signature)** — a **time-limited, scoped URL** that grants a *specific* permission (read/write) to a *specific* blob/container for a *limited* time — to hand to a **client** (browser, mobile app) so it can upload/download **directly** without routing bytes through your server:

```csharp
// Generate a read SAS valid for 1 hour, give the URL to a client to download directly:
var sasUri = blob.GenerateSasUri(BlobSasPermissions.Read, DateTimeOffset.UtcNow.AddHours(1));
```

**User-delegation SAS** (signed with the managed identity, not the account key) is the secure modern form — it doesn't require the account key at all. SAS is the pattern for **direct client access** (offload uploads/downloads from your server), with least-privilege, expiring access.

---

## Access tiers (cost)

Blob storage has **access tiers** trading storage cost vs access cost/latency — match the tier to data temperature:

| Tier | For | Storage cost | Access cost/latency |
|---|---|---|---|
| **Hot** | frequently accessed | higher | low |
| **Cool** | infrequent (≥30 days) | lower | higher |
| **Cold** | rarely accessed (≥90 days) | lower still | higher |
| **Archive** | long-term backup | lowest | **must rehydrate** (hours) before read |

**Lifecycle management** policies auto-transition blobs between tiers by age (e.g., Hot → Cool after 30 days → Archive after a year) — significant cost savings for data that ages. Archive is offline-ish: you must **rehydrate** before reading (slow), so only for true cold storage.

---

## Other features

- **Metadata & tags** — attach key/value metadata to blobs; **blob index tags** are queryable.
- **Concurrency** — **ETags** + conditional headers (`If-Match`) for optimistic concurrency ([Ch19 §07](../19-EFCore/07-Concurrency.md) covers the concept) to avoid lost updates.
- **Versioning & soft delete** — recover overwritten/deleted blobs.
- **Events** — blob create/delete events via Event Grid ([08-EventGrid-EventHubs.md](08-EventGrid-EventHubs.md)) — e.g., trigger a Function on upload ([03-Functions.md](03-Functions.md)).

---

## Large transfers: parallelism and resumability

```csharp
var blob = container.GetBlobClient($"exports/{exportId}.csv");
await blob.UploadAsync(stream, new BlobUploadOptions
{
    HttpHeaders = new BlobHttpHeaders { ContentType = "text/csv" },
    TransferOptions = new StorageTransferOptions
    {
        MaximumConcurrency = 8,                    // parallel block uploads
        MaximumTransferSize = 8 * 1024 * 1024,     // 8 MB blocks
    },
    Conditions = new BlobRequestConditions { IfNoneMatch = ETag.All },   // fail if it already exists
}, ct);
```

The SDK splits large uploads into **blocks** and commits them at the end, so a failed upload doesn't leave a half-written blob. Use **ETag conditions** (`IfMatch`, `IfNoneMatch`) for optimistic concurrency when several writers may touch the same blob.

## Letting clients upload and download directly

Don't proxy multi-GB files through your API. Give the client a short-lived, narrowly scoped **SAS URL** and let the browser talk to Blob Storage directly. Prefer a **user delegation SAS**, which is signed with an Entra-issued key rather than the account key:

```csharp
var service = new BlobServiceClient(new Uri(accountUrl), new DefaultAzureCredential());
UserDelegationKey key = await service.GetUserDelegationKeyAsync(DateTimeOffset.UtcNow, DateTimeOffset.UtcNow.AddMinutes(15));

var sas = new BlobSasBuilder
{
    BlobContainerName = "uploads", BlobName = $"{userId}/{Guid.NewGuid()}.jpg",
    Resource = "b", ExpiresOn = DateTimeOffset.UtcNow.AddMinutes(10),
};
sas.SetPermissions(BlobSasPermissions.Create | BlobSasPermissions.Write);
var uploadUri = new BlobUriBuilder(new Uri($"{accountUrl}/uploads/{sas.BlobName}"))
{ Sas = sas.ToSasQueryParameters(key, service.AccountName) }.ToUri();
```

Configure **CORS** on the storage account for browser uploads. React to finished uploads with **Event Grid** (`BlobCreated` events) instead of polling ([08-EventGrid-EventHubs.md](08-EventGrid-EventHubs.md)).

## Data protection features

- **Soft delete** (blobs and containers) and **versioning** recover from accidental deletes and overwrites.
- **Immutable storage** (time-based retention or legal hold) gives WORM compliance.
- **Lifecycle management policies** move blobs automatically between **Hot → Cool → Cold → Archive**, or delete them by age, with no code needed.
- **Redundancy**: LRS (one datacenter), ZRS (zones), GRS/GZRS (paired region). Choose based on your durability requirements and budget.
- A **hierarchical namespace** (Data Lake Storage Gen2) adds real directories and atomic renames, for analytics workloads.

---

## Common bugs
### Buffering large blobs in memory

Loading a multi-GB blob fully into memory (`byte[]`/`BinaryData`) causes memory spikes/OOM. **Stream** uploads/downloads ([Ch15 §01](../15-IO/01-FileSystem.md)).

### Routing client uploads through your server

Proxying large user uploads/downloads through your app wastes bandwidth/CPU. Issue a **SAS** so clients upload/download **directly** to/from storage.

### Account keys instead of identity/user-delegation SAS

Account keys are powerful and leakable. Use **managed identity + RBAC** for app access and **user-delegation SAS** (key-less) for client access ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)).

### Forgetting Archive rehydration

Archive-tier blobs can't be read directly — you must rehydrate (hours). Don't archive data you might need quickly; use lifecycle policies thoughtfully.

### Treating blob "folders" as real

Blob storage is flat; paths are virtual (part of the name). List by **prefix** to enumerate a "folder" — there's no real directory object.

---

## Performance notes

Throughput scales with parallelism. Use the SDK's concurrent block transfers, and spread hot blobs across names (many clients hammering one blob are limited per blob). Serve public static content through a **CDN / Front Door** in front of the storage account, rather than straight from storage, for global latency and egress cost.

## When to use / when to avoid

- **Use** Blob Storage for files, media, exports, backups and large objects, with metadata (owner, status, blob name) kept in your database.
- **Avoid** it for data you query by content or update in place at high frequency (use a database), and avoid proxying large blobs through your app servers (use SAS and direct access).

---

## Summary

- **Azure Blob Storage** is scalable object storage (**account → container → blob**; block/append/page blob types) for files and unstructured data, via `Azure.Storage.Blobs` with **managed identity** ([01-OverviewAndIdentity.md](01-OverviewAndIdentity.md)); "folders" are virtual (flat namespace, list by prefix).
- **Stream** uploads/downloads (the SDK does parallel block transfer) — never buffer large blobs fully in memory ([Ch15 §01](../15-IO/01-FileSystem.md)).
- **Access**: **managed identity + RBAC** for app access; **SAS** (ideally **user-delegation SAS** — keyless) for time-limited, scoped **direct client** upload/download, offloading bytes from your server.
- **Access tiers** (Hot/Cool/Cold/Archive) trade storage vs access cost — use **lifecycle policies** to auto-tier aging data; Archive requires **rehydration**. Use ETags for concurrency, and blob **events** to trigger Functions ([03-Functions.md](03-Functions.md)).

→ Next: [06-CosmosDB.md](06-CosmosDB.md)
