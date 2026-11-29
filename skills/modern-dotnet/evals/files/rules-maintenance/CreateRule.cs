public static class CreateRule
{
    public static CreateRuleOutcome Handle(string name) => new RuleCreated(Guid.NewGuid(), name);
}

public abstract record CreateRuleOutcome;
public sealed record RuleCreated(Guid Id, string Name) : CreateRuleOutcome;
