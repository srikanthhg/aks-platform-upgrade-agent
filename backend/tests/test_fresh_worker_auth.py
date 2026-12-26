"""A resumed job may land on a worker that has no Azure CLI session."""
import json
import subprocess
from datetime import datetime, timezone
from types import SimpleNamespace

from agents import upgrade
from agents.validation import ValidationAgent
from config import get_settings
from graph.approval import approval_plan_hash

NODES = {'items': [{'metadata': {'name': 'n1'}, 'status': {'conditions': [{'type': 'Ready', 'status': 'True'}]}}]}


def test_resume_on_fresh_worker_logs_in_before_using_azure(monkeypatch):
    calls, logged_in = [], []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[:2] == ['az', 'login']:
            if '--subscription' in command:
                return SimpleNamespace(returncode=2, stdout='', stderr='unrecognized arguments: --subscription')
            logged_in.append(True)
        elif command[0] == 'az' and not logged_in:
            return SimpleNamespace(returncode=1, stdout='', stderr="Please run 'az login'")
        body = NODES if command[:3] == ['kubectl', 'get', 'nodes'] else {'items': []}
        return SimpleNamespace(returncode=0, stdout=json.dumps(body), stderr='')

    class Ledger:
        def begin(self, **kwargs): return None
        def succeed(self, key, result): pass
        def fail(self, key, error): pass

    settings = get_settings()
    monkeypatch.setattr(settings, 'azure_auth_mode', 'managed_identity')
    monkeypatch.setattr(settings, 'azure_managed_identity_client_id', 'client-id')
    monkeypatch.setattr(settings, 'allow_real_upgrades', True)
    monkeypatch.setattr(subprocess, 'run', fake_run)
    monkeypatch.setattr(upgrade, 'UpgradeOperationLedger', Ledger)

    state = {
        'cluster': {'resource_group': 'rg', 'cluster_name': 'aks', 'subscription_id': 'sub',
                    'details': {'kubernetesVersion': '1.31.1'}, 'nodepools': [{'name': 'system'}],
                    'available_upgrades': {'controlPlaneProfile': {'upgrades': [{'kubernetesVersion': '1.32.1'}]}}},
        'workflow': {'thread_id': 'resumed'},
        'validation': {'status': 'PASS'},
        'upgrade': {'target_version': '1.32.1', 'dry_run': False, 'max_surge': '33%'},
        'approval': {'approved': True, 'approved_by': 'op', 'approved_at': datetime.now(timezone.utc).isoformat()},
    }
    state['approval']['plan_hash'] = approval_plan_hash(state)

    result = upgrade.UpgradeAgent().run(state)

    assert result['upgrade']['status'] == 'SUCCEEDED'
    assert calls[0][:3] == ['az', 'login', '--identity']


def test_validation_logs_in_before_get_credentials(monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command[:3])
        return SimpleNamespace(returncode=0, stdout=json.dumps({'items': []}), stderr='')

    monkeypatch.setattr(get_settings(), 'azure_auth_mode', 'managed_identity')
    monkeypatch.setattr(subprocess, 'run', fake_run)

    ValidationAgent().run({'cluster': {'resource_group': 'rg', 'cluster_name': 'aks'}})

    assert calls[:2] == [['az', 'login', '--identity'], ['az', 'aks', 'get-credentials']]
