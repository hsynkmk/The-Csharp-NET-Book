# Testing Blazor Components with bUnit

## What it is

**bUnit** is the component-testing library for Blazor ([Ch27](../27-Blazor/README.md)). It renders a component **in-memory** (no browser, no server, no real DOM), lets you pass parameters, inject services, trigger events, and assert on the rendered markup — all on a standard test runner ([01-xUnit.md](01-xUnit.md)). It's the unit-test layer for Blazor UI: fast, isolated, focused on component *logic* (conditional rendering, event handling, parameter reactions), not real-browser behavior.

```csharp
public class CounterTests : TestContext {
    [Fact]
    public void Clicking_increments() {
        var cut = RenderComponent<Counter>();
        cut.Find("button").Click();
        cut.Find("p").MarkupMatches("<p>Count: 1</p>");
    }
}
```

> bUnit is covered in depth in **[Ch27 §12](../27-Blazor/12-Testing.md)** (the Blazor chapter). This section summarizes it in the testing context and connects it to the broader test strategy ([07-TestStrategy.md](07-TestStrategy.md)).

## Why it exists

Blazor components mix markup, state, event handling, parameters, DI services and JavaScript interop. Testing them through a real browser (Playwright/Selenium) is slow and flaky. **bUnit** renders components **in memory** with a test renderer, lets you trigger events, and asserts on the produced markup in milliseconds, so most component behavior can be tested like ordinary unit tests.

---

## The essentials (recap)

- **`TestContext`** is the render host + DI container. `RenderComponent<T>(...)` renders the component (`cut` = "component under test").
- **Parameters / cascading values** are supplied via a strongly-typed builder: `RenderComponent<T>(p => p.Add(c => c.Name, "Ada").AddCascadingValue(theme))`.
- **Query** the rendered markup with CSS selectors (`cut.Find("button")`, `cut.FindAll("li")`); **assert** with `MarkupMatches` (semantic HTML comparison) or FluentAssertions ([04-Assertions.md](04-Assertions.md)) on text/attributes.
- **Trigger events** (`Click`, `Change`, `Input`, `Submit`) to test the event→handler→re-render loop ([Ch27 §04](../27-Blazor/04-EventHandling.md)).
- **Inject fakes** into `Services` (Moq/NSubstitute — [03-Mocking.md](03-Mocking.md)) so the component's data fetch hits a test double.
- **Async**: use `WaitForState`/`WaitForAssertion` to wait for the render to settle after `OnInitializedAsync` before asserting.
- **JS interop**: configure bUnit's `JSInterop` (Loose/Strict) since there's no real JS runtime ([Ch27 §09](../27-Blazor/09-JSInterop.md)).

```csharp
[Fact]
public async Task Renders_loaded_data() {
    var api = Substitute.For<IProductApi>();
    api.GetAsync(1).Returns(new Product { Name = "Widget" });
    Services.AddSingleton(api);

    var cut = RenderComponent<ProductPage>(p => p.Add(c => c.Id, 1));
    cut.WaitForState(() => cut.Find("h1").TextContent == "Widget");
    cut.Find("h1").TextContent.Should().Be("Widget");
}
```

---

## What bUnit is (and isn't) for

- **Is for**: fast, isolated tests of component *logic* — conditional rendering, event handlers updating state, parameter reactions, validation outcomes, that the right service calls happen.
- **Isn't for**: real-browser concerns — CSS/layout/visual rendering, actual JS execution, cross-browser behavior, or full end-to-end user flows. bUnit renders in-memory without a real DOM/browser, so it can't catch styling or real-browser bugs.

For end-to-end Blazor testing in a real browser, use **Playwright** ([02-BenchmarkDotNet.md](../32-Performance/02-BenchmarkDotNet.md) is unrelated; E2E is discussed in [07-TestStrategy.md](07-TestStrategy.md)) — drive the actual rendered app, clicking through real pages. bUnit (unit) and Playwright (E2E) are complementary layers of the strategy.

---

## Where it fits in the strategy

In the test pyramid/trophy ([07-TestStrategy.md](07-TestStrategy.md)), bUnit sits at the **component-unit** layer for Blazor:

```
        E2E (Playwright — real browser, few)
   Integration (WebApplicationFactory — pipeline)
 Component (bUnit — many, fast)  ← Blazor UI logic
      Unit (xUnit + mocks — many, fastest)
```

Most Blazor UI logic should be covered by fast bUnit component tests; reserve a smaller number of Playwright E2E tests for critical real-browser user journeys. This keeps the suite fast (most tests are in-memory) while still validating the real thing where it matters.

---

## A fuller example: parameters, services, events and async

```csharp
public sealed class OrderListTests : TestContext          // bUnit 1.x base class (2.x renames it, see below)
{
    [Fact]
    public void Shows_orders_and_raises_selection()
    {
        var api = Substitute.For<IOrderApi>();
        api.GetOrdersAsync(Arg.Any<CancellationToken>()).Returns([new OrderDto(1, "Open"), new OrderDto(2, "Shipped")]);
        Services.AddSingleton(api);                       // DI for the component

        int? selected = null;
        var cut = RenderComponent<OrderList>(ps => ps
            .Add(p => p.Title, "My orders")
            .Add(p => p.OnSelected, (int id) => selected = id));   // EventCallback parameter

        cut.WaitForState(() => cut.FindAll("li").Count == 2);    // wait for async OnInitializedAsync to finish
        cut.FindAll("li")[1].Click();

        Assert.Equal(2, selected);
        cut.Find("h2").MarkupMatches("<h2>My orders</h2>");     // semantic HTML comparison
    }
}
```

## Common test needs

- **JS interop**: bUnit's `JSInterop` mock. Set it to strict (fail on unexpected calls) and set up expected calls with `JSInterop.Setup<T>("identifier", args)`, or `JSInterop.Mode = JSRuntimeMode.Loose` for tolerant tests.
- **Authentication**: `this.AddTestAuthorization().SetAuthorized("alice").SetRoles("Admin")` for components that use `AuthorizeView` or `[Authorize]`.
- **Navigation**: inject the fake `NavigationManager` and assert on `Uri` after a click.
- **Snapshot of complex markup**: combine bUnit with Verify for large outputs.

**Versions:** bUnit 2.x renamed several APIs (for example the base context type and `RenderComponent` → `Render`). Check the bUnit docs for the version you use. The concepts are unchanged.

---

## Common bugs
### Asserting before async render settles

Asserting right after `RenderComponent` for a component with async lifecycle sees the pre-data state. Use `WaitForState`/`WaitForAssertion` ([Ch27 §12](../27-Blazor/12-Testing.md)).

### Unregistered services

A component injecting a service not registered in `Services` throws at render. Register all dependencies (real or mocked) first.

### Brittle raw-string markup assertions

Exact string equality on markup breaks on whitespace/attribute order. Use `MarkupMatches` (semantic comparison).

### Treating bUnit as E2E

It renders in-memory without a browser — it won't catch CSS/layout/real-JS issues. Use Playwright for true end-to-end coverage.

### Unconfigured JS interop

Components calling `IJSRuntime` fail in tests unless you configure bUnit's `JSInterop`. Set it up (or use Loose mode) for interop-using components.

---

## Performance notes

bUnit tests run in milliseconds and in parallel, so you can afford hundreds. Keep a **small** Playwright suite for real-browser concerns (CSS, layout, actual JS, cross-browser behavior) and full journeys ([27-Blazor/12-Testing.md](../27-Blazor/12-Testing.md)).

## When to use / when to avoid

- **Use** bUnit for component logic: rendering based on parameters and state, event handling, service interactions, conditional UI.
- **Avoid** it for visual and layout verification or real JavaScript behavior. Use browser tests for those.

---

## Summary

- **bUnit** unit-tests Blazor components **in-memory** (no browser/server) on a standard test runner — fast, isolated tests of rendering, events, parameters, and state; covered in depth in **[Ch27 §12](../27-Blazor/12-Testing.md)**.
- Render with **`TestContext.RenderComponent<T>`** (strongly-typed parameters/cascading values), **query** via CSS selectors, **assert** with `MarkupMatches`/FluentAssertions, **trigger events**, **inject fakes** into `Services`, and use **`WaitForState`/`WaitForAssertion`** for async lifecycle + configure **`JSInterop`** for interop.
- bUnit tests component **logic**, **not** styling/real-browser behavior; pair it with **Playwright** E2E for critical real-browser journeys.
- In the **test strategy** ([07-TestStrategy.md](07-TestStrategy.md)), bUnit is the broad, fast **component-unit** layer for Blazor; keep E2E focused and few.

→ Next: [02-BenchmarkDotNet.md](../32-Performance/02-BenchmarkDotNet.md)
