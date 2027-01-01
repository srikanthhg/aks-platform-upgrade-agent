from __future__ import annotations

from typing import Any
from langgraph.types import interrupt
from agents.discovery import DiscoveryAgent
from agents.validation import ValidationAgent
from agents.upgrade import UpgradeAgent
from agents.reporting import ReportingAgent
from agents.notification import NotificationAgent
from agents.ai_advisor import AIAdvisor
from agents.supervisor import SupervisorAgent
from graph.approval import approval_plan_hash
from graph.state import AKSUpgradeState
from tools.logger import logger
from ai_security.boundary import redact_text

_discovery, _validation, _upgrade = DiscoveryAgent(), ValidationAgent(), UpgradeAgent()
_reporting, _notification, _ai_advisor = ReportingAgent(), NotificationAgent(), AIAdvisor()
_supervisor = SupervisorAgent()


def _safe(name: str, fn, state: AKSUpgradeState) -> dict[str, Any]:
    try:
        logger.info('Executing node %s', name)
        return fn(dict(state))
    except Exception as exc:
        logger.error('Node %s failed error_type=%s', name, type(exc).__name__)
        return {'error': redact_text(str(exc)), 'workflow': {**state.get('workflow', {}), 'status': 'FAILED', 'current_step': name}}


def discovery_node(state): return _safe('discovery', _discovery.run, state)
def validation_node(state): return _safe('validation', _validation.run, state)
def upgrade_node(state): return _safe('upgrade', _upgrade.run, state)


def version_lifecycle_notification_node(state):
    # Alert delivery is best-effort and must never block the upgrade workflow.
    try:
        result = _notification.send_version_lifecycle(dict(state))
        logger.info('Kubernetes lifecycle notification sent=%s skipped=%s', result.get('sent'), result.get('skipped'))
        return {'notifications': {**state.get('notifications', {}), 'version_lifecycle': result}}
    except Exception as exc:
        logger.error('Kubernetes lifecycle notification failed error_type=%s', type(exc).__name__)
        return {'notifications': {**state.get('notifications', {}), 'version_lifecycle': {'sent': False, 'error': type(exc).__name__}}}


def ai_advisor_node(state):
    try:
        result = _ai_advisor.assess(dict(state))
        logger.info('Azure OpenAI advisor status: %s', result.get('status'))
        return {'ai_advisor': result}
    except Exception as exc:
        logger.error('AI advisor failed; continuing without AI advice error_type=%s', type(exc).__name__)
        return {'ai_advisor': {'enabled': True, 'status': 'UNAVAILABLE', 'summary': 'Azure OpenAI analysis failed. Continue using deterministic validation only.', 'error': redact_text(str(exc))[:1000], 'risks': [], 'recommendations': [], 'questions': [], 'advisory_only': True}}


def supervisor_node(state):
    try:
        result = _supervisor.assess(dict(state))
        logger.info('Supervisor decision: %s', result.get('decision'))
        return {'supervisor': result}
    except Exception as exc:
        # Fail closed for the supervisor decision; deterministic gates still run
        # and a model outage must never trigger an upgrade.
        logger.error('Supervisor failed; stopping workflow error_type=%s', type(exc).__name__)
        return {'supervisor': {'enabled': True, 'status': 'UNAVAILABLE', 'decision': 'STOP', 'rationale': 'Supervisor analysis unavailable; workflow stopped safely.', 'error': redact_text(str(exc))[:1000], 'advisory_only': True}}


def pre_report_node(state):
    report = _reporting.pre(dict(state))
    return {'reports': {**state.get('reports', {}), 'pre_upgrade_report': report}}


def post_report_node(state):
    report = _reporting.post(dict(state))
    return {'reports': {**state.get('reports', {}), 'post_upgrade_report': report}}


def validation_notification_node(state): return {'notifications': {**state.get('notifications', {}), 'validation': _notification.send('validation', dict(state))}}
def approval_notification_node(state): return {'notifications': {**state.get('notifications', {}), 'approval': _notification.send('approval', dict(state))}}
def started_notification_node(state): return {'notifications': {**state.get('notifications', {}), 'started': _notification.send('started', dict(state))}}
def final_notification_node(state): return {'notifications': {**state.get('notifications', {}), 'final': _notification.send('final', dict(state))}}


def approval_node(state):
    plan_hash = approval_plan_hash(dict(state))
    response = interrupt({
        'type': 'aks_upgrade_approval',
        'cluster_name': state.get('cluster', {}).get('cluster_name'),
        'resource_group': state.get('cluster', {}).get('resource_group'),
        'target_version': state.get('upgrade', {}).get('target_version'),
        'dry_run': state.get('upgrade', {}).get('dry_run', True),
        'nodepools': [p.get('name') for p in state.get('cluster', {}).get('nodepools', []) if p.get('name')],
        'validation_status': state.get('validation', {}).get('status'),
        'warnings': state.get('validation', {}).get('warnings', []),
        'ai_advisor': state.get('ai_advisor', {}),
        'supervisor': state.get('supervisor', {}),
        'plan_hash': plan_hash,
    })
    if not isinstance(response, dict):
        raise PermissionError('Approval response must be a JSON object.')
    approved_value = response.get('approved', False)
    if not isinstance(approved_value, bool):
        raise PermissionError('Approval response must contain a boolean approved value.')
    approved = approved_value
    approved_by = response.get('approved_by')
    approved_at = response.get('approved_at')
    comment = response.get('comment')
    if comment is not None and (not isinstance(comment, str) or len(comment) > 1000):
        raise PermissionError('Approval comment must be a string of at most 1000 characters.')
    if approved and response.get('plan_hash') != plan_hash:
        raise PermissionError('Approval does not match the current upgrade plan. Request a new approval.')
    if approved and (not isinstance(approved_by, str) or not approved_by.strip()):
        raise PermissionError('An authenticated operator identity is required for approval.')
    if approved and (not isinstance(approved_at, str) or not approved_at.strip()):
        raise PermissionError('A timestamped operator approval is required.')
    return {'approval': {'approved': approved, 'approved_by': approved_by, 'comment': comment, 'plan_hash': plan_hash, 'approved_at': approved_at, 'status': 'APPROVED' if approved else 'REJECTED'}}


def stop_node(state):
    status = 'REJECTED' if state.get('approval', {}).get('status') == 'REJECTED' else 'FAILED' if state.get('error') else 'STOPPED'
    result = {'workflow': {**state.get('workflow', {}), 'status': status, 'current_step': 'stop'}}
    notifications = state.get('notifications', {})
    if 'final' not in notifications:
        final = _notification.send('final', {**state, 'upgrade': {**state.get('upgrade', {}), 'status': status}})
        result['notifications'] = {**notifications, 'final': final}
    return result


def complete_node(state): return {'workflow': {**state.get('workflow', {}), 'status': state.get('upgrade', {}).get('status', 'COMPLETED'), 'current_step': 'complete'}}
