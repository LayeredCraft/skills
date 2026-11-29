# Rule creation

Reject names longer than 80 characters with the existing validation response. Reserve the name `system` regardless of letter case and return `409` for it. Keep the successful response and the current deployment target. The operation that creates a rule owns the reserved name check.
