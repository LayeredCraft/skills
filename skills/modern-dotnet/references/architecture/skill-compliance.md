# Verify skill compliance

**Summary.** Put the skill check in the application's agent instructions. Use CI for dependency and file rules, and record the references and any deviations in the PR.

## Contents

- [Start the task with the skill](#start-the-task-with-the-skill)
- [Check architecture in CI](#check-architecture-in-ci)
- [Record evidence in the PR](#record-evidence-in-the-pr)

## Start the task with the skill

Put this checklist near the top of the application's `AGENTS.md`. Use the exact name `modern-dotnet` and add the installed path if agents need help finding it. Apply the checklist to C#/.NET application changes and architecture reviews, including work that starts with a branch or an existing plan.

- [ ] Before implementation, open `modern-dotnet/SKILL.md`, read Code placement and the references that apply, and identify the files or projects that own the change.
- [ ] If the skill is missing, stop before editing. Try `find-skills` or the skill installer. If the skill is still unavailable, ask the user how to proceed.
- [ ] If guidance is missing, record the gap and a skill update task in the plan. Use conservative .NET defaults. Record deliberate deviations and their reasons in the plan or PR.
- [ ] If delegating, include the path to `SKILL.md` and the required reference paths in each subagent prompt. Require the subagent to read them before editing. Review its diff against those references.

## Check architecture in CI

Encode agreed rules in the application's existing test suite or analyzers. Run the checks on every PR and have each failure report the offending project, dependency, or source file.

| Rule                                                               | Check                                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project references point in the agreed direction                   | Resolve the MSBuild project graph, including conditional references for each supported target. Assert the allowed project-reference edges. For example, Application may reference Domain, while the host can reference Application and Infrastructure.                                                |
| Application stays independent of transports and concrete providers | Check resolved assemblies and source dependencies for forbidden HTTP, broker, and provider types. A project-reference check alone misses dependencies introduced by NuGet or framework references. Add narrow exceptions for explicit choices such as an Application-owned EF Core context interface. |
| HTTP files are named by operation                                  | Check the known route folders. Each operation mapping lives in `<Operation>Endpoint.cs` and maps one operation. Allow named group files to apply a prefix and policy and call the individual mappings. Scope this check to areas that have adopted the convention.                                    |

For a direct project-reference check, query MSBuild's evaluated `ProjectReference` items and compare their paths to the agreed list. Run it for every supported target and configuration that changes the references. With separate `Api` and `Worker` projects, check that each can reference Application and Infrastructure and that neither references the other.

```sh
dotnet msbuild src/App.Application/App.Application.csproj -getItem:ProjectReference -property:TargetFramework=net11.0
```

Add a check when a violation would be costly or repeated. Build the project with its actual SDK and inspect the diff for judgment calls such as whether a scoped refactor warrants a new operation file. CI can check these outcomes. The review evidence records which guidance the agent used.

## Record evidence in the PR

Add these checks to the application PR template. Include the build or test command and result alongside them.

- [ ] Loaded `modern-dotnet` before editing.
- [ ] Checked the applicable references. Name the references and the affected operations.
- [ ] Recorded deliberate deviations and why they were needed, or wrote `None`.

When the application adopts this gate, keep the PR open for changes if the evidence is missing or the skill was read after editing. To clear the gate, read the skill and relevant references, recheck the diff, fix or explain deviations, and record when the review happened and what was checked. Leave the before-edit box unchecked if the check happened later. Approve after the reviewer verifies the recorded recheck and any deviations.

For a management API change, check that route files are split by operation, Application registers its own handlers, and expected outcomes are modeled as unions when the target supports them. Confirm that persistence-sensitive HTTP write tests use the real provider. [Code placement](code-placement.md), [Registration by project](../implementation/configuration-and-options.md#registration-by-project), [Expected outcomes](../implementation/expected-outcomes.md), [HTTP write tests](../implementation/testing.md#verify-http-writes-with-the-real-provider).
