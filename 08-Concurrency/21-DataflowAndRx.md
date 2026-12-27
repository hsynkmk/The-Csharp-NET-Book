# Dataflow Pipelines & Reactive Streams

## What it is

Two libraries for work that **flows** through several steps:

- **TPL Dataflow** (`System.Threading.Tasks.Dataflow`, part of .NET): you connect blocks into a pipeline. Each block has its own queue and its own degree of parallelism. Good for **processing work**.
- **Rx.NET** (`System.Reactive` package): LINQ-style operators over a stream of **events over time**. Good for **reacting to events**, such as typing, clicks or sensor values.

```mermaid
flowchart LR
    S[Product IDs] -->|SendAsync| D["TransformBlock<br/>download<br/>4 at a time"]
    D --> B["BatchBlock<br/>groups of 100"]
    B --> W["ActionBlock<br/>save to database<br/>1 at a time"]
```

## Why it exists

You can build all of this from tasks and channels. With one producer and one consumer, do that: [channels](13-Channels.md) are simpler. These libraries pay off when there are several steps with different speeds, when you need batching, branching or joining, or when **time** is part of the logic ("after 300 ms without a new key press").

| You need | Use |
|---|---|
| Queue between a producer and a consumer | `Channel<T>` |
| Same async work for many items, limited parallelism | `Parallel.ForEachAsync` |
| Several steps, each with its own parallelism, batching, branches | TPL Dataflow |
| Debounce, throttle, combine or time out **events** | Rx |
| Pull results one by one from a source | `IAsyncEnumerable<T>` |

---

## A complete Dataflow pipeline

```csharp
var download = new TransformBlock<int, Product>(
    id => client.GetProductAsync(id, ct),
    new ExecutionDataflowBlockOptions
    {
        MaxDegreeOfParallelism = 4,
        BoundedCapacity = 50,
        CancellationToken = ct
    });

var batch = new BatchBlock<Product>(100, new GroupingDataflowBlockOptions { BoundedCapacity = 200 });

var save = new ActionBlock<Product[]>(
    products => repository.SaveAllAsync(products, ct),
    new ExecutionDataflowBlockOptions { BoundedCapacity = 2 });

var link = new DataflowLinkOptions { PropagateCompletion = true };
download.LinkTo(batch, link);
batch.LinkTo(save, link);

foreach (int id in productIds)
    if (!await download.SendAsync(id, ct)) break;     // false: the block has stopped accepting

download.Complete();           // no more input
await save.Completion;         // wait for the LAST block
```

What each part does:

- **`MaxDegreeOfParallelism`** (default 1): how many items a block handles at once. `TransformBlock` still sends its results out **in input order**. Set `EnsureOrdered = false` if you don't need that.
- **`BoundedCapacity`** (default unlimited): how many items a block holds. When it's full, the previous block has to wait, and in the end `SendAsync` waits. That's backpressure. Without it, a fast producer fills your memory. Set it on **every** block, because one unbounded block breaks the chain.
- **`PropagateCompletion`** (default `false`): passes "finished" and "failed" on to the next block. Without it, `await save.Completion` never returns.
- **`SendAsync` or `Post`**: `Post` returns `false` at once if the block is full, and the item is lost if you ignore the result. Use `SendAsync` with bounded blocks.
- **`BatchBlock`** sends the last, incomplete batch when it completes. For a slow stream, call `batch.TriggerBatch()` from a timer so items don't wait for the batch to fill.

### Blocks to know

| Block | In → out |
|---|---|
| `TransformBlock<A, B>` | one in, one out |
| `TransformManyBlock<A, B>` | one in, many out (for example a page → its links) |
| `ActionBlock<A>` | the end of a pipeline |
| `BufferBlock<A>` | a queue |
| `BatchBlock<A>` | many in, one array out |
| `BroadcastBlock<A>` | gives each linked block the **latest** item. A slow, bounded target can miss items |
| `JoinBlock<A, B>` | waits for one of each and outputs a pair |

### Branches

A link can have a filter. Items that match no link stay in the block, block everything behind them, and the pipeline never finishes. Always add a last link without a filter:

```csharp
orders.LinkTo(express,  link, o => o.IsExpress);
orders.LinkTo(standard, link);                       // everything else

// or drop the rest on purpose:
orders.LinkTo(DataflowBlock.NullTarget<Order>());
```

### Errors

An unhandled exception **faults the block**. It throws away its queue, accepts nothing more (`SendAsync` returns `false`), and passes the failure on. Awaiting the last block throws an `AggregateException` that wraps the original, one level deeper for each block. Use `Flatten()` to get to it.

Usually one bad item shouldn't stop an import of 50,000. Catch inside the block, and turn the failure into data:

```csharp
public readonly record struct Result<T>(T? Value, Exception? Error);

var download = new TransformBlock<int, Result<Product>>(async id =>
{
    try { return new(await client.GetProductAsync(id, ct), null); }
    catch (HttpRequestException ex) { return new(default, ex); }
}, options);

download.LinkTo(saveGood,  link, r => r.Error is null);
download.LinkTo(logFailed, link);
```

---

## Rx in five minutes

An `IObservable<T>` **pushes** values to you, where an `IEnumerable<T>` waits for you to pull them. Rx adds the operators.

The classic example is search-as-you-type. Without Rx it needs a timer, a cancellation token source and a flag. With Rx:

```csharp
IObservable<string> typed = Observable
    .FromEventPattern<TextChangedEventArgs>(searchBox, nameof(searchBox.TextChanged))
    .Select(_ => searchBox.Text);

IDisposable subscription = typed
    .Throttle(TimeSpan.FromMilliseconds(300))                                  // wait for a pause in typing
    .DistinctUntilChanged()                                                    // same text again? skip
    .Select(text => Observable.FromAsync(ct => api.SearchAsync(text, ct)))     // start a search
    .Switch()                                                                  // a new search cancels the old one
    .ObserveOn(SynchronizationContext.Current!)                                // back to the UI thread
    .Subscribe(ShowResults, ShowError);
```

```mermaid
sequenceDiagram
    participant U as User
    participant T as Throttle 300 ms
    participant S as Switch
    U->>T: "l"
    U->>T: "la"
    U->>T: "lap"
    Note over T: 300 ms without input
    T->>S: "lap": start search 1
    U->>T: "laptop"
    Note over T: 300 ms without input
    T->>S: "laptop": cancel search 1, start search 2
    S-->>U: results for "laptop" only
```

`Switch` solves the problem people forget: without it, a slow answer for "lap" can arrive after the answer for "laptop" and overwrite it.

### Operators worth knowing

| Operator | Meaning |
|---|---|
| `Throttle(t)` | emit a value after `t` **without** a newer one. Other libraries call this *debounce* |
| `Sample(t)` | emit the latest value every `t` |
| `Buffer(count)` / `Buffer(t)` | collect values into lists |
| `Merge`, `CombineLatest`, `Switch` | join several streams |
| `Timeout(t)`, `Retry(n)` | fail when it's quiet for too long, subscribe again after an error |
| `ObserveOn(ctx)` | choose where the following steps run |

### Rules

- **Nothing happens until you subscribe.** Most observables are *cold*: every `Subscribe` starts the work again, so two subscribers can mean two HTTP calls. Share one with `Publish().RefCount()`. Events are *hot*: they fire whether or not you listen.
- **Dispose the subscription**, or the event keeps your object alive ([09-MemoryPerformance/13-MemoryLeaks.md](../09-MemoryPerformance/13-MemoryLeaks.md)).
- **An error ends the stream.** After `OnError` nothing more arrives. Handle errors **inside** the inner observable (`FromAsync(...).Catch(...)`), or the first failed search kills the search box.
- **Rx has no backpressure.** If the source is faster than you, sample, buffer or drop.
- Don't put `async` code in `Subscribe(async x => ...)`. That's `async void`. Use `Select(x => Observable.FromAsync(...)).Concat()`.

### Testing with virtual time

Rx takes its clock from a scheduler, so tests don't have to wait. `TestScheduler` is in the `Microsoft.Reactive.Testing` package:

```csharp
[Fact]
public void Search_waits_for_a_pause()
{
    var clock = new TestScheduler();
    var typed = clock.CreateHotObservable(
        OnNext(TimeSpan.FromMilliseconds(100).Ticks, "l"),       // using static ReactiveTest
        OnNext(TimeSpan.FromMilliseconds(200).Ticks, "lap"));
    var searches = new List<string>();

    typed.Throttle(TimeSpan.FromMilliseconds(300), clock).Subscribe(searches.Add);
    clock.AdvanceTo(TimeSpan.FromSeconds(5).Ticks);              // five seconds pass instantly

    Assert.Equal(["lap"], searches);
}
```

---

## Common bugs

### The pipeline never finishes

Check three things: `Complete()` on the first block, `PropagateCompletion = true` on every link, and no items stuck behind a filter.

### Waiting for the first block

`await download.Completion` only says that downloading is done. Wait for the **last** block.

### Memory grows during a big import

A block without `BoundedCapacity` accepts everything. Set it on all blocks and feed the first one with `SendAsync`.

### Two blocks feeding one block

With `PropagateCompletion` on both links, the first source that finishes completes the target while the other is still sending. Complete it yourself: `await Task.WhenAll(a.Completion, b.Completion); target.Complete();`

### Using Rx for a work queue

Rx has no backpressure and stops at the first error. Use channels or Dataflow for work that must not get lost. And none of these survive a restart: durable work belongs in a database or a message broker ([24-Messaging](../24-Messaging/README.md)).

---

## Summary

- One queue between two parts → channels. Same work for many items → `Parallel.ForEachAsync`.
- **Dataflow** = a pipeline of blocks. Set `BoundedCapacity`, propagate completion, use `SendAsync`, wait for the last block, and catch expected errors inside the block.
- Items that match no link block the pipeline. Add an unfiltered last link.
- **Rx** = operators over events in time: `Throttle`, `DistinctUntilChanged` and `Switch` make a correct live search in a few lines.
- Rx subscriptions must be disposed, an error ends the stream, and there's no backpressure.

→ Back to [Chapter 08 README](README.md)
