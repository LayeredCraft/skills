# Minimal API request validation

**Summary.** Use built-in validation for request shape, JSON settings for strict contracts, and Application for checks that depend on business state.

## Contents

- [Register validation in the assembly that provides metadata](#register-validation-in-the-assembly-that-provides-metadata)
- [Maintain validation on earlier targets](#maintain-validation-on-earlier-targets)
- [Validate fields and cross-field rules](#validate-fields-and-cross-field-rules)
- [Reject unknown JSON properties](#reject-unknown-json-properties)
- [Customize validation responses](#customize-validation-responses)
- [Use a filter for HTTP-specific checks](#use-a-filter-for-http-specific-checks)

## Register validation in the assembly that provides metadata

Enable built-in Minimal API validation with `AddValidation()` before building the host. The generator runs in the compilation containing the call and emits a resolver for the models it discovers. Call it in `Program.cs` or a named HTTP registration method when the host owns the endpoints and DTOs. When a referenced assembly owns the endpoints and DTOs, call `AddValidation()` from a registration method in that assembly and invoke it from the host. The host generator cannot see the referenced project's route declarations. [ASP.NET Core validation across assemblies](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/validation?view=aspnetcore-11.0#register-validation-across-assemblies).

For DTOs in a separate contracts library, the documented registration pattern also works. Register in the library and use `[ValidatableType]` for root DTOs that the library generator cannot discover from route signatures. Plain class libraries need the matching `Microsoft.Extensions.Validation` package. SDK 11.0.100 can also discover public DTOs used directly in route signatures in the host. Verify the actual route with invalid input, especially after moving DTOs or endpoints. Missing metadata can leave the handler accepting invalid requests without an exception or log entry.

```csharp
// In the assembly that generates validation metadata.
public static class ManagementApiRegistration
{
    public static IServiceCollection AddManagementApi(this IServiceCollection services)
    {
        return services.AddValidation();
    }
}
```

## Maintain validation on earlier targets

Built-in Minimal API validation with `AddValidation()` starts in ASP.NET Core 10. On earlier targets such as `net8.0`, keep the existing validation path. If there is none, validate a flat request explicitly with `Validator.TryValidateObject` and `validateAllProperties: true`, then return the app's validation response before calling Application. Use a shared endpoint filter when multiple routes need the same validation. `TryValidateObject` does not recursively validate nested objects. For nested DTOs, use the app's existing recursive validator or explicitly validate the nested values. Controllers keep their MVC model validation. [ASP.NET Core 10 validation support](https://learn.microsoft.com/en-us/aspnet/core/release-notes/aspnetcore-10.0#validation-support-in-minimal-apis), [MVC model validation](https://learn.microsoft.com/en-us/aspnet/core/mvc/models/validation).

## Validate fields and cross-field rules

Use DataAnnotations for required values, lengths, ranges, and other field checks. In built-in validation, `IValidatableObject.Validate` runs only after property validation succeeds. Use it for relationships between fields and attach each error to the relevant member when possible. To test a cross-field failure, provide individually valid fields. Keep pure request checks here. The Application handler still checks rule syntax and semantics, duplicate names, and stale revisions. Domain types enforce their own invariants.

```csharp
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed class ScheduleRuleRequest : IValidatableObject
{
    [Required, StringLength(100)]
    public string? Name { get; init; }

    [Required]
    public DateTimeOffset? StartsAt { get; init; }

    [Required]
    public DateTimeOffset? EndsAt { get; init; }

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (StartsAt is { } start && EndsAt is { } end && end <= start)
            yield return new ValidationResult("End must be after start.", [nameof(EndsAt)]);
    }
}
```

## Reject unknown JSON properties

For a strict request contract, apply `[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]` to the DTO. Apply it to nested request types that also need strict matching. Set `ConfigureHttpJsonOptions(options => options.SerializerOptions.UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow)` only when all affected contracts are meant to be strict. Unknown properties fail JSON binding before validation and before the handler. Check compatibility with existing clients before tightening an established contract. [System.Text.Json unmapped members](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/missing-members).

## Customize validation responses

Register `AddProblemDetails` to use `IProblemDetailsService` for validation errors. Use `ProblemDetailsOptions.CustomizeProblemDetails` for shared metadata such as the request trace ID. Preserve the errors on `HttpValidationProblemDetails`. Binding failures can also produce this type, so verify the response for malformed JSON and unknown properties separately from DTO validation errors. [Minimal API validation responses](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/minimal-apis/responses?view=aspnetcore-11.0#customize-validation-error-responses-using-iproblemdetailsservice).

## Use a filter for HTTP-specific checks

Use `IEndpointFilter` when several routes share an HTTP rule that needs request context outside the DTO, such as comparing a bound argument with request metadata. Attach it to the endpoints or group that need it. Use an endpoint check for one route, authorization policies for access control, and Application for decisions shared with workers or listeners. Keep field and cross-field validation in annotations and `IValidatableObject`. [Minimal API filters](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/minimal-apis/min-api-filters?view=aspnetcore-11.0).
