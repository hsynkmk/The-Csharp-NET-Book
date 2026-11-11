# Chapter 31 — Testing

> Unit tests, integration tests, real dependencies in containers, component tests, mocking, assertions, property-based testing, and a strategy that ties them together. If it isn't tested, it doesn't work, and if the tests are flaky, nobody believes them.

**Prerequisites**: most of the book, since testing is how you exercise everything else. DI ([Chapter 17](../17-HostingDIConfig/README.md)) for test doubles and `WebApplicationFactory`, and ASP.NET Core ([Chapter 18](../18-AspNetCore/README.md)) for integration tests.

**Time to read**: ~8–10 hours.

---

## What's in this chapter

| File | What it covers |
|---|---|
| [01-xUnit.md](01-xUnit.md) | `[Fact]`/`[Theory]`, data sources, lifecycle, `IAsyncLifetime`, fixtures, parallelism, xUnit v3 and Microsoft.Testing.Platform. |
| [02-NUnitMSTest.md](02-NUnitMSTest.md) | NUnit and MSTest: attribute mapping, instance lifecycle differences, assertions, choosing and migrating. |
| [03-Mocking.md](03-Mocking.md) | Test-double vocabulary; Moq, NSubstitute, FakeItEasy; mocking `HttpClient`; when not to mock. |
| [04-Assertions.md](04-Assertions.md) | FluentAssertions (and its v8 licensing), AwesomeAssertions, Shouldly, assertion scopes, good failure messages. |
| [05-IntegrationTesting.md](05-IntegrationTesting.md) | `WebApplicationFactory<TEntryPoint>`, replacing services, database fidelity, test auth handler, isolation. |
| [06-PropertyBased.md](06-PropertyBased.md) | FsCheck (generation and shrinking), property patterns, Bogus for realistic data. |
| [07-TestStrategy.md](07-TestStrategy.md) | Pyramid vs trophy, what to mock vs integrate, coverage, flakiness, determinism. |
| [08-TestContainers.md](08-TestContainers.md) | Throwaway Docker databases and brokers in tests; keeping them fast. |
| [09-bUnit.md](09-bUnit.md) | Testing Blazor components: rendering, events, parameters, services, JS interop. |
| [Questions.md](Questions.md) | Drilling questions. |
| [Coding.md](Coding.md) | Unit and integration tests, mocks, containers, components, property tests, flaky-test fixes. |

**Benchmarking** (BenchmarkDotNet) lives in [Chapter 32 §02 — Performance](../32-Performance/02-BenchmarkDotNet.md), next to the profilers.

---

## Learning objectives

After this chapter you should be able to:
- Write isolated, parallel-safe unit tests in xUnit and read NUnit/MSTest suites.
- Choose between stubs, mocks and fakes, and avoid over-mocking.
- Test an ASP.NET Core app end to end in memory, against a real database.
- Find edge cases automatically with property-based tests.
- Design a test strategy that is fast, trustworthy and deterministic.

→ Begin: [01-xUnit.md](01-xUnit.md)
