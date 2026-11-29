using System.ComponentModel.DataAnnotations;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

app.MapPost("/rules", (CreateRuleRequest request) =>
{
    var issues = new List<ValidationResult>();
    if (!Validator.TryValidateObject(request, new ValidationContext(request), issues, validateAllProperties: true))
        return Results.BadRequest(issues.Select(issue => issue.ErrorMessage).ToArray());

    return CreateRule.Handle(request.Name!) switch
    {
        RuleCreated created => Results.Created($"/rules/{created.Id}", created),
        _ => throw new InvalidOperationException("Unknown outcome.")
    };
});

app.Run();

public sealed record CreateRuleRequest([property: Required, StringLength(80)] string? Name);
