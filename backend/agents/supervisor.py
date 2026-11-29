from __future__ import annotations

import json
from typing import Any

from config import get_settings


class SupervisorAgent:
    """LLM coordinator for existing specialist agents; never executes Azure actions."""

    def assess(self, state: dict[str, Any]) -> dict[str, Any]:
        settings = get_settings()
        specialists = {
            "discovery": {
                "role": "Collect AKS cluster, version, upgrade-target, and node-pool facts.",
                "status": "COMPLETED" if state.get("cluster") else "MISSING",
            },
            "validation": {
                "role": "Run deterministic Kubernetes health and upgrade-readiness checks.",
                "status": (state.get("validation") or {}).get("status", "MISSING"),
            },
            "ai_advisor": {
                "role": "Provide advisory risk analysis from discovered facts.",
                "status": (state.get("ai_advisor") or {}).get("status", "MISSING"),
            },
            "approval": {
                "role": "Obtain authenticated human approval for risky or real upgrades.",
                "status": (state.get("approval") or {}).get("status", "PENDING"),
            },
            "upgrade": {
                "role": "Execute the approved control-plane then node-pool upgrade plan.",
                "status": (state.get("upgrade") or {}).get("status", "NOT_STARTED"),
            },
            "reporting": {
                "role": "Produce pre-upgrade and post-upgrade reports.",
                "status": "PENDING",
            },
        }
        validation_status = (state.get("validation") or {}).get("status")
        if validation_status not in {"PASS", "WARNING"}:
            return {
                "enabled": bool(settings.ai_enabled),
                "status": "BLOCKED",
                "decision": "STOP",
                "rationale": "Deterministic validation did not pass. The workflow must stop before approval or upgrade.",
                "delegated_agents": ["validation"],
                "specialists": specialists,
                "advisory_only": True,
            }

        if not settings.ai_enabled:
            return {
                "enabled": False,
                "status": "DISABLED",
                "decision": "CONTINUE",
                "rationale": "Supervisor model is not configured; continue through deterministic workflow gates.",
                "delegated_agents": ["reporting", "approval"],
                "specialists": specialists,
                "advisory_only": True,
            }

        from openai import AzureOpenAI
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider

        client_args: dict[str, Any] = {
            "azure_endpoint": settings.azure_openai_endpoint,
            "api_version": settings.azure_openai_api_version,
            "timeout": 30.0,
            "max_retries": 1,
        }
        if settings.azure_openai_api_key:
            client_args["api_key"] = settings.azure_openai_api_key
        else:
            client_args["azure_ad_token_provider"] = get_bearer_token_provider(
                DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
            )

        context = {
            "request": state.get("request_text", ""),
            "cluster": state.get("cluster", {}),
            "validation": state.get("validation", {}),
            "ai_advisor": state.get("ai_advisor", {}),
            "upgrade_request": state.get("upgrade", {}),
            "specialists": specialists,
        }
        response = AzureOpenAI(**client_args).chat.completions.create(
            model=settings.azure_openai_deployment,
            temperature=0,
            max_tokens=700,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are the supervisor of a multi-agent AKS upgrade workflow. "
                        "Coordinate the specialist agents using only the supplied state. "
                        "Return JSON with decision (CONTINUE or STOP), rationale (string), "
                        "and delegated_agents (array chosen only from discovery, validation, "
                        "ai_advisor, approval, upgrade, reporting). STOP when validation "
                        "is unsafe, required facts are missing, or specialist findings show "
                        "a material unresolved risk. Never approve an upgrade, call tools, "
                        "run commands, change Azure resources, or override deterministic "
                        "validation or human approval. The supervisor is advisory; all "
                        "execution remains behind deterministic workflow gates."
                    ),
                },
                {"role": "user", "content": json.dumps(context, default=str)},
            ],
        )
        raw = response.choices[0].message.content or "{}"
        result = json.loads(raw)
        decision = str(result.get("decision", "")).upper()
        if decision not in {"CONTINUE", "STOP"}:
            raise ValueError("Supervisor returned an invalid decision")
        allowed_agents = {"discovery", "validation", "ai_advisor", "approval", "upgrade", "reporting"}
        delegated = result.get("delegated_agents", [])
        if not isinstance(delegated, list):
            delegated = []
        delegated = [str(name) for name in delegated if str(name) in allowed_agents][:6]
        return {
            "enabled": True,
            "status": "COMPLETED",
            "decision": decision,
            "rationale": str(result.get("rationale", ""))[:2000],
            "delegated_agents": delegated,
            "specialists": specialists,
            "deployment": settings.azure_openai_deployment,
            "advisory_only": True,
        }
