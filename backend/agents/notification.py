from __future__ import annotations

from typing import Any

from tools.teams import TeamsNotifier


class NotificationAgent:
    def __init__(self):
        self.notifier = TeamsNotifier()

    def send(self, kind: str, state: dict[str, Any]) -> dict[str, Any]:
        cluster = state.get('cluster', {})
        facts = {
            'Cluster': cluster.get('cluster_name'),
            'Resource group': cluster.get('resource_group'),
            'Target version': state.get('upgrade', {}).get('target_version'),
            'Validation': state.get('validation', {}).get('status'),
            'Upgrade': state.get('upgrade', {}).get('status'),
        }
        titles = {
            'validation': 'AKS validation result',
            'approval': 'AKS approval required',
            'started': 'AKS upgrade started',
            'final': 'AKS upgrade result',
        }
        return self.notifier.send(titles[kind], f'Workflow event: {kind}', facts)

    def send_version_lifecycle(self, state: dict[str, Any]) -> dict[str, Any]:
        lifecycle = state.get('version_lifecycle', {})
        status = lifecycle.get('status')
        if status not in {'ENDING_SOON', 'EOL'}:
            return {'sent': False, 'skipped': True, 'reason': 'no_actionable_lifecycle_finding'}
        cluster = state.get('cluster', {})
        facts = {
            'Cluster': cluster.get('cluster_name'),
            'Resource group': cluster.get('resource_group'),
            'Installed Kubernetes version': lifecycle.get('version'),
            'Upstream lifecycle status': status,
            'Upstream EOL date': lifecycle.get('eol_date') or 'past EOL; date unavailable',
            'Lifecycle data source': lifecycle.get('source'),
            'Scope': lifecycle.get('scope'),
        }
        title = 'AKS Kubernetes version reached upstream EOL' if status == 'EOL' else 'AKS Kubernetes version approaching upstream EOL'
        return self.notifier.send(title, lifecycle.get('message', 'Review the cluster Kubernetes version.'), facts)
