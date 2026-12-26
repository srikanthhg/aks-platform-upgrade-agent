from unittest.mock import patch
from datetime import datetime, timezone, timedelta

import pytest

from agents.upgrade import UpgradeAgent
from graph.approval import approval_plan_hash


class FakeCLI:
    def __init__(self, *args, **kwargs):
        pass

    def upgrade_control_plane(self, *args, **kwargs):
        return {'status': 'DRY_RUN' if kwargs['dry_run'] else 'SUCCEEDED'}

    def upgrade_nodepool(self, *args, **kwargs):
        return {'status': 'DRY_RUN' if kwargs['dry_run'] else 'SUCCEEDED'}


def valid_state(*, dry_run=True, validation='PASS'):
    return {
        'cluster': {
            'resource_group': 'rg',
            'cluster_name': 'aks',
            'subscription_id': 'sub',
            'details': {'kubernetesVersion': '1.31.1'},
            'available_upgrades': {},
            'nodepools': [{'name': 'systempool'}],
        },
        'workflow': {'thread_id': 'test-thread'},
        'validation': {'status': validation, 'warnings': []},
        'approval': {'approved': False},
        'upgrade': {'target_version': '1.32.1', 'dry_run': dry_run, 'max_surge': '33%'},
    }


@patch('agents.upgrade.validate_target_version')
@patch('agents.upgrade.AzureCLI', FakeCLI)
def test_dry_run_never_executes_real_upgrade(validate):
    result = UpgradeAgent().run(valid_state())
    assert result['upgrade']['status'] == 'DRY_RUN_COMPLETED'
    assert result['upgrade']['dry_run'] is True


def test_warning_requires_approval_even_for_dry_run():
    with pytest.raises(PermissionError, match='approval'):
        UpgradeAgent().run(valid_state(validation='WARNING'))


def test_real_upgrade_requires_approval_even_when_validation_passes(monkeypatch):
    from agents import upgrade
    monkeypatch.setattr(upgrade, 'get_settings', lambda: type('Settings', (), {'allow_real_upgrades': True, 'default_dry_run': True, 'approval_ttl_minutes': 30})())
    with pytest.raises(PermissionError, match='every real AKS upgrade'):
        UpgradeAgent().run(valid_state(dry_run=False))


def test_real_upgrade_requires_approval_plan_hash(monkeypatch):
    from agents import upgrade
    monkeypatch.setattr(upgrade, 'get_settings', lambda: type('Settings', (), {'allow_real_upgrades': True, 'default_dry_run': True, 'approval_ttl_minutes': 30})())
    state = valid_state(dry_run=False)
    state['approval'] = {'approved': True, 'approved_by': 'operator@example.com', 'approved_at': datetime.now(timezone.utc).isoformat(), 'plan_hash': 'wrong'}
    with pytest.raises(PermissionError, match='plan has changed'):
        UpgradeAgent().run(state)


@patch('agents.upgrade.validate_target_version')
@patch('agents.upgrade.AzureCLI', FakeCLI)
def test_real_upgrade_with_matching_approval_can_execute(validate, monkeypatch):
    from agents import upgrade
    checks = []
    monkeypatch.setattr(upgrade.UpgradeAgent, '_verify', staticmethod(lambda state, stage, **kw: checks.append(stage)))
    monkeypatch.setattr(upgrade, 'get_settings', lambda: type('Settings', (), {'allow_real_upgrades': True, 'default_dry_run': True, 'approval_ttl_minutes': 30})())
    class FakeLedger:
        def __init__(self): self.results = {}
        def begin(self, **kwargs): return self.results.get(kwargs['operation_key'])
        def succeed(self, key, result): self.results[key] = result
        def mark_unknown(self, key, error): pass
    monkeypatch.setattr(upgrade, 'UpgradeOperationLedger', FakeLedger)
    state = valid_state(dry_run=False)
    state['approval'] = {'approved': True, 'approved_by': 'operator@example.com', 'approved_at': datetime.now(timezone.utc).isoformat()}
    state['approval']['plan_hash'] = approval_plan_hash(state)
    result = UpgradeAgent().run(state)
    assert result['upgrade']['status'] == 'SUCCEEDED'
    assert checks == ['before the upgrade', 'before node pool systempool', 'after the upgrade']



def test_expired_approval_is_rejected(monkeypatch):
    from agents import upgrade
    monkeypatch.setattr(upgrade, 'get_settings', lambda: type('Settings', (), {'allow_real_upgrades': True, 'default_dry_run': True, 'approval_ttl_minutes': 30})())
    state = valid_state(dry_run=False)
    state['approval'] = {
        'approved': True,
        'approved_by': 'operator@example.com',
        'approved_at': (datetime.now(timezone.utc) - timedelta(minutes=31)).isoformat(),
    }
    state['approval']['plan_hash'] = approval_plan_hash(state)
    with pytest.raises(PermissionError, match='expired'):
        UpgradeAgent().run(state)



def test_operation_ledger_reuses_successful_result_without_resubmitting():
    from agents.upgrade import UpgradeAgent
    class ExistingSuccessLedger:
        def begin(self, **kwargs): return {'operation': 'already-completed'}
    called = []
    result = UpgradeAgent._run_operation(
        ledger=ExistingSuccessLedger(), operation_key='thread:control-plane:1.32.1',
        thread_id='thread', cluster_key='sub:rg:aks', operation_type='control_plane',
        target='1.32.1', operation=lambda: called.append(True) or {'operation': 'new-submit'},
    )
    assert result == {'operation': 'already-completed'}
    assert called == []


def test_operation_ledger_marks_uncertain_submission_unknown_and_never_replays():
    from agents.upgrade import UpgradeAgent
    class FakeLedger:
        def __init__(self): self.unknown = None
        def begin(self, **kwargs): return None
        def mark_unknown(self, key, error): self.unknown = (key, error)
        def succeed(self, key, result): raise AssertionError('must not mark failed call successful')
    ledger = FakeLedger()
    def fail(): raise TimeoutError('connection dropped after request submission')
    with pytest.raises(TimeoutError):
        UpgradeAgent._run_operation(
            ledger=ledger, operation_key='thread:control-plane:1.32.1', thread_id='thread',
            cluster_key='sub:rg:aks', operation_type='control_plane', target='1.32.1', operation=fail,
        )
    assert ledger.unknown == ('thread:control-plane:1.32.1', 'connection dropped after request submission')
