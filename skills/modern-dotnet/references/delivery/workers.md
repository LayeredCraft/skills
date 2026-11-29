# Workers and jobs

**Summary.** Keep scheduling, dependency scopes, and shutdown in the host. A worker, scheduled job, or CLI invokes an Application operation.

## Contents

- [Choose the host](#choose-the-host)
- [Register and start worker services](#register-and-start-worker-services)
- [Example of a scoped worker](#example-of-a-scoped-worker)
- [Handle failures and verify behavior](#handle-failures-and-verify-behavior)
- [Example of an in-process event pipeline](#example-of-an-in-process-event-pipeline)

## Choose the host

Treat a scheduled job, polling worker, or CLI command as an entry point. Translate the trigger to application input and call the handler directly in a new design. A worker and an HTTP endpoint can call the same Application operation. Use the existing application entry point when it owns required validation or transactions. Keep the loop, schedule, shutdown, concurrency limits, and exit behavior with the host. Keep business rules and the commit with the operation and its domain types. See [custom startup and shutdown](../implementation/configuration-and-options.md#show-custom-startup-and-shutdown) for how to show the host's lifecycle in `Program.cs`.

- Use a run-once executable when an external scheduler starts the job. Pass the logical processing window when a retry needs to process the same work. Define overlap and catch-up behavior with the scheduler.
- Use `BackgroundService` for a long-running loop in a .NET host. Registering with `AddHostedService` gives the worker a singleton lifetime. Resolve the handler and context inside a scope for each independent run or work item. Give parallel operations separate contexts.
- A CLI owns arguments, output, and exit codes. It can use the same handler as a scheduled job when both execute the same operation.

## Register and start worker services

Use `AddHostedService<T>()` in the executable that runs the service. An `Api` project can register it on `WebApplicationBuilder.Services`. In a separate `Worker` project, show Generic Host composition in its own `Program.cs`. [Entry-point projects](../architecture/code-placement.md#name-entry-point-projects).

```csharp
var builder = Host.CreateApplicationBuilder(args);
builder.Services.AddBillingApplication();
builder.Services.AddBillingInfrastructure(builder.Configuration);
builder.Services.AddHostedService<BillingWorker>();
await builder.Build().RunAsync();
```

Use `BackgroundService` for a long-running loop and `IHostedService` for explicit startup and shutdown work. On .NET 10 and later, `BackgroundService.ExecuteAsync` runs in the background from the beginning. If initialization must finish before processing or serving traffic, coordinate it explicitly. Await a preflight before starting the Generic Host, gate dependent work on completion, or expose readiness when the instance can start while it initializes. [BackgroundService startup change](https://learn.microsoft.com/en-us/dotnet/core/compatibility/extensions/10.0/backgroundservice-executeasync-task).

## Example of a scoped worker

```csharp
public sealed class BillingWorker(IServiceScopeFactory scopes) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromMinutes(5));

        while (await timer.WaitForNextTickAsync(stoppingToken))
        {
            await using var scope = scopes.CreateAsyncScope();
            var handler = scope.ServiceProvider.GetRequiredService<ReconcileInvoices>();
            await handler.HandleAsync(stoppingToken);
        }
    }
}
```

## Handle failures and verify behavior

This loop runs one operation at a time. Unexpected failures reach the host. Choose backoff and retry only for work that can safely repeat. Keep permanent failures visible. Use a checkpoint when restarting a long or multi-step job would otherwise lose progress or repeat effects. For an external call, use the provider's idempotency support when available and reconcile an unknown outcome before repeating the effect.

Use a controllable trigger in component tests and a real database for persistence behavior. [.NET worker services](https://learn.microsoft.com/en-us/dotnet/core/extensions/workers), [Scoped hosted services](https://learn.microsoft.com/en-us/dotnet/core/extensions/scoped-service).

## Example of an in-process event pipeline

A long-running console app polls a forum for new topics. The poller owns the cursor and sends `NewTopic` to the fetch worker. The fetch worker loads the post and sends `PostFetched` to the archive, log, and notification workers. Each owns its own effect. The host wires the routes and owns shutdown and the exit code.

Call the next operation directly when it can share the caller's timing and failure behavior. Use a [bounded queue](consumers.md#in-process-delivery) when a stage needs its own backlog or concurrency.

To test the routing, use a fetch queue with capacity one and pause the first fetch. Fill the queue with the next topic, then let the first fetch finish. Verify that it can publish its result and begin the next fetch.
