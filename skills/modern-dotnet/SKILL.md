---
name: modern-dotnet
description: >-
  Use whenever asked to write, add, or change code in a C#/.NET application,
  even for a single new class, method, endpoint, handler, or business rule.
  Also use when creating a new application, feature, service, worker, listener,
  Lambda, or CLI in .NET, or when reviewing .NET application changes or
  designing or changing .NET architecture and project structure. Covers C# 15+
  application patterns, ASP.NET Core Minimal APIs, EF Core, domain modeling,
  request validation, typed outcomes, dependency injection, live configuration,
  and integration and component tests. Apply it when implementing an existing
  plan or starting a branch for .NET application changes. The request or
  repository context can establish that the work is .NET. Git-only requests
  use git-workflow.
  For standalone syntax explanations use language guidance.
  For class-library trimming or Native AOT compatibility use
  dotnet-aot-library-validation.
---

# Modern .NET

Use C# 15 and .NET 11 or later for new apps when deployment supports them. In an existing app, check the SDK, target framework, compiler settings, and deployment runtime. Keep those settings unless the task includes an upgrade. Use validation and outcome patterns supported by the existing target. Read nearby code and tests, then use the simplest design that makes the operation and its owner clear.

## Apply the skill

1. Before editing or delegating, read [Code placement](references/architecture/code-placement.md) and identify the owner, including when following an existing plan.
2. Read the references below that match the work. Start with their summaries and contents, then jump to the sections you need.
3. When writing or reviewing `Program.cs`, check that you can trace host creation, ordered configuration, named registrations, `Build()`, and the run sequence from that file. Keep custom startup gates and shutdown decisions visible and delegate each step's implementation. For web hosts, also check middleware order and top-level endpoint mappings. See [host composition](references/implementation/configuration-and-options.md#keep-startup-focused-on-composition).
4. Use ASP.NET Core Minimal APIs for new HTTP endpoints. Call handlers directly in new designs. For scoped changes, follow established names and preserve the existing public contract, authorization, validation, and transaction behavior. Name the concrete reason for each new boundary.
   Use `Api` for the HTTP executable and `Worker` for a separate background executable. Both call Application operations and compose their own dependencies. See [entry-point projects](references/architecture/code-placement.md#name-entry-point-projects).
5. Before handing off a change, check the diff against the references you used. For missing guidance, record a follow-up and use conservative .NET defaults. If delegating, give each subagent the path to this skill and require the relevant references before edits. For project checks and PR evidence, see [Verify skill compliance](references/architecture/skill-compliance.md).

## References

| Task                                                  | Reference                                                                           |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------- |
| EF Core, CQRS, inline SQL, commits, events            | [Persistence and writes](references/architecture/persistence-and-writes.md)         |
| Unions, Result, Option, pattern matching              | [Expected outcomes](references/implementation/expected-outcomes.md)                 |
| Implementing or composing Map, Bind, and Tap          | [Functional helpers](references/implementation/functional-helpers.md)               |
| HTTP and Minimal APIs                                 | [HTTP endpoints](references/delivery/api-feature-slices.md)                         |
| Request DTOs, validation, strict JSON, or filters     | [Request validation](references/delivery/request-validation.md)                     |
| Worker, scheduled job, or CLI                         | [Workers and jobs](references/delivery/workers.md)                                  |
| Queue, stream, event listener, or Lambda              | [Event listeners and Lambda](references/delivery/consumers.md)                      |
| Host lifecycle, DI, settings, or live snapshots       | [Configuration and options](references/implementation/configuration-and-options.md) |
| Test design or shared fixtures                        | [Integration and component tests](references/implementation/testing.md)             |
| Architecture checks, agent instructions, or PR review | [Verify skill compliance](references/architecture/skill-compliance.md)              |

Every reference, including every new page, must start with a brief summary and a linked table of contents directly after its title, before the detailed guidance. Keep the contents in sync with the page's sections.
