from __future__ import annotations

from typing import Any

from tools.azure_cli import AzureCLI
from upgrade.lifecycle import check_kubernetes_version_lifecycle


class DiscoveryAgent:
    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        cluster = state['cluster']
        cli = AzureCLI(subscription_id=cluster.get('subscription_id'))
        rg, name = cluster['resource_group'], cluster['cluster_name']
        details = cli.discover_cluster(rg, name)
        nodepools = cli.get_nodepools(rg, name)
        upgrades = cli.get_available_upgrades(rg, name)
        lifecycle = check_kubernetes_version_lifecycle(details.get('kubernetesVersion'))
        return {
            'cluster': {**cluster, 'details': details, 'nodepools': nodepools, 'available_upgrades': upgrades},
            'version_lifecycle': lifecycle,
        }
