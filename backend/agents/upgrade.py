from __future__ import annotations

import time
from typing import Any
from datetime import datetime, timezone

from agents.validation import ValidationAgent
from config import get_settings
from graph.approval import approval_plan_hash
from services.operation_ledger import UpgradeOperationLedger
from tools.azure_cli import AzureCLI
from upgrade.versioning import validate_target_version


class UpgradeAgent:
    def run(self, state: dict[str, Any]) -> dict[str, Any]:
        settings = get_settings()
        cluster, upgrade = state['cluster'], state['upgrade']
        dry_run = bool(upgrade.get('dry_run', settings.default_dry_run))
        if not dry_run and not settings.allow_real_upgrades:
            raise PermissionError('Real upgrades are disabled. Set ALLOW_REAL_UPGRADES=true and submit dry_run=false explicitly.')
        if state.get('validation', {}).get('status') not in {'PASS', 'WARNING'}:
            raise RuntimeError('Upgrade cannot start without a successful pre-upgrade validation.')

        approval = state.get('approval', {})
        if state.get('validation', {}).get('status') == 'WARNING' and not approval.get('approved'):
            raise PermissionError('Human approval is required when validation has warnings.')
        if not dry_run:
            if not approval.get('approved'):
                raise PermissionError('Human approval is required for every real AKS upgrade.')
            if not approval.get('approved_by'):
                raise PermissionError('A verified operator identity is required for every real AKS upgrade.')
            if not approval.get('approved_at'):
                raise PermissionError('A timestamped operator approval is required for every real AKS upgrade.')
            try:
                approved_at = datetime.fromisoformat(str(approval['approved_at']).replace('Z', '+00:00'))
                age_seconds = (datetime.now(timezone.utc) - approved_at).total_seconds()
            except (TypeError, ValueError) as exc:
                raise PermissionError('The operator approval timestamp is invalid.') from exc
            if age_seconds < 0 or age_seconds > settings.approval_ttl_minutes * 60:
                raise PermissionError('The operator approval has expired. Request a new approval.')
            expected_hash = approval_plan_hash(state)
            if approval.get('plan_hash') != expected_hash:
                raise PermissionError('The approved upgrade plan has changed. Request a new approval.')

        current = cluster.get('details', {}).get('kubernetesVersion')
        target = upgrade['target_version']
        validate_target_version(current, target, cluster.get('available_upgrades', {}))

        cli = AzureCLI(subscription_id=cluster.get('subscription_id'))
        rg, name = cluster['resource_group'], cluster['cluster_name']
        thread_id = state.get('workflow', {}).get('thread_id')
        if not dry_run and not thread_id:
            raise RuntimeError('A workflow thread_id is required for idempotent real-upgrade execution.')

        ledger = UpgradeOperationLedger() if not dry_run else None
        cluster_key = (
            f"{cluster.get('subscription_id') or 'default'}:{rg}:{name}".lower()
        )
        steps: list[dict[str, Any]] = []

        if not dry_run:
            self._verify(state, 'before the upgrade', attempts=1)

        control_key = f"{thread_id}:control-plane:{target}" if thread_id else ""
        control = self._run_operation(
            ledger=ledger,
            operation_key=control_key,
            thread_id=thread_id or "",
            cluster_key=cluster_key,
            operation_type="control_plane",
            target=target,
            operation=lambda: cli.upgrade_control_plane(rg, name, target, dry_run=dry_run),
        )
        steps.append({'name': 'Control plane', 'status': 'DRY_RUN' if dry_run else 'SUCCEEDED', 'details': control})

        pools = []
        for pool in cluster.get('nodepools', []):
            pool_name = pool.get('name')
            if not pool_name:
                continue
            if not dry_run:
                self._verify(state, f'before node pool {pool_name}')
            pool_key = f"{thread_id}:nodepool:{pool_name}:{target}" if thread_id else ""
            details = self._run_operation(
                ledger=ledger,
                operation_key=pool_key,
                thread_id=thread_id or "",
                cluster_key=cluster_key,
                operation_type=f"nodepool:{pool_name}",
                target=target,
                operation=lambda pool_name=pool_name: cli.upgrade_nodepool(
                    rg, name, pool_name, target, upgrade.get('max_surge', '33%'), dry_run=dry_run
                ),
            )
            item = {'name': pool_name, 'status': 'DRY_RUN' if dry_run else 'SUCCEEDED', 'details': details}
            pools.append(item)
            steps.append(item)

        if not dry_run:
            self._verify(state, 'after the upgrade')

        status = 'DRY_RUN_COMPLETED' if dry_run else 'SUCCEEDED'
        return {'upgrade': {**upgrade, 'dry_run': dry_run, 'status': status, 'steps': steps, 'nodepool_results': pools}}

    @staticmethod
    def _verify(state: dict[str, Any], stage: str, attempts: int = 10, delay_seconds: int = 30) -> None:
        """Stop the upgrade if deterministic health checks fail. Pods need time to settle."""
        for attempt in range(attempts):
            validation = ValidationAgent().run(state)['validation']
            if validation['status'] != 'FAIL':
                return
            if attempt + 1 < attempts:
                time.sleep(delay_seconds)
        failed = ', '.join(c['name'] for c in validation.get('errors', []))
        raise RuntimeError(f'Health check failed {stage}: {failed}')

    @staticmethod
    def _run_operation(
        *,
        ledger: UpgradeOperationLedger | None,
        operation_key: str,
        thread_id: str,
        cluster_key: str,
        operation_type: str,
        target: str,
        operation,
    ) -> dict[str, Any]:
        if ledger is None:
            return operation()

        cached = ledger.begin(
            operation_key=operation_key,
            thread_id=thread_id,
            cluster_key=cluster_key,
            operation_type=operation_type,
            target_version=target,
        )
        if cached is not None:
            return cached
        try:
            result = operation()
        except Exception as exc:
            # Azure may have accepted the request before the CLI/network failed.
            # Preserve UNKNOWN so a later worker cannot blindly submit it again.
            ledger.mark_unknown(operation_key, str(exc))
            raise
        ledger.succeed(operation_key, result)
        return result
