# AI security and agent trust controls

## Enforced in this change

### Untrusted context boundary
- User request text, cluster metadata, node-pool properties, validation messages, logs and advisor findings are treated as untrusted data when sent to Azure OpenAI.
- Context is recursively bounded, nested structures are capped, and common credential-bearing fields and token patterns are redacted before serialization.
- Context size is capped to reduce prompt abuse and uncontrolled token/cost consumption.
- Prompts explicitly instruct models to treat supplied context as data rather than instructions. This is defense in depth, not a prompt-injection detector.

### Model output boundary
- Advisor output is parsed as JSON and checked against a narrow schema with bounded string arrays.
- Supervisor output is restricted to STOP/CONTINUE and a fixed specialist allowlist.
- Unknown output fields such as `approved`, `execute_upgrade` or tool directives are discarded.
- Invalid, oversized or malformed responses fail closed. The supervisor node stops the workflow on failure.
- Advisor and supervisor remain advisory. They cannot execute Azure CLI or kubectl and cannot grant human approval.

### Tool boundary
- The advisor retains only three read-only fact tools.
- Tool names are explicitly allowlisted, tool arguments must be an empty JSON object, and tool calls remain bounded.
- No model-generated shell command, Azure CLI command, kubectl command or arbitrary function dispatch is accepted.

### Approval boundary
- Human approval must contain a real JSON boolean. Strings such as `"false"` are rejected instead of being truthily coerced to `true`.
- Approval comments are type-checked and length-bounded.
- Existing plan-hash, authenticated-actor and approval timestamp checks remain required for real upgrades.

### Error handling
- Exceptions surfaced into workflow state are passed through secret redaction before being persisted or returned.

## Important controls still required before production

1. Integrate and configure a managed prompt-injection detector (for example Azure AI Prompt Shields) at the API/agent boundary, including indirect prompt injection tests against logs, events, annotations and tool outputs. This PR does not claim Prompt Shields integration.
2. Configure Azure OpenAI with private networking where supported, managed identity, least-privilege data-plane roles, approved model/deployment, content filtering and quota/rate limits.
3. Apply API and worker network egress restrictions; allow only required Azure endpoints and private dependencies.
4. Ensure tool credentials are never included in prompts, traces, logs, error messages or model-visible state. Use Key Vault/managed identity and rotate any previously exposed credentials.
5. Add runtime DLP/content scanning for outbound model context and generated reports, and verify redaction against real telemetry formats.
6. Run adversarial red-team tests for direct/indirect prompt injection, data exfiltration, tool misuse, malformed model output, denial-of-service and cross-tenant access.
7. Validate that approval endpoints always derive the approver identity from the verified access token and that no client-supplied actor field is trusted.
8. Verify production Azure RBAC, private PostgreSQL, private DNS, storage, Container Apps ingress/egress, audit retention and incident response.

## Security boundary

Prompt instructions and regex redaction are not sufficient security boundaries by themselves. Deterministic authorization, allowlisted tools, least-privilege identities, network controls and human approval must remain authoritative. A passing unit-test suite does not establish production readiness.
