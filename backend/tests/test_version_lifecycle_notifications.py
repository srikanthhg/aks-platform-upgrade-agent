from unittest.mock import Mock

from agents.notification import NotificationAgent


def test_version_lifecycle_notification_skips_supported_and_unknown_versions():
    agent = NotificationAgent()
    agent.notifier = Mock()
    for status in ("SUPPORTED", "UNKNOWN"):
        result = agent.send_version_lifecycle({"version_lifecycle": {"status": status}})
        assert result["skipped"] is True
    agent.notifier.send.assert_not_called()


def test_version_lifecycle_notification_sends_eol_finding():
    agent = NotificationAgent()
    agent.notifier = Mock()
    agent.notifier.send.return_value = {"sent": True, "status_code": 200}
    state = {
        "cluster": {"cluster_name": "aks-prod", "resource_group": "rg-prod"},
        "version_lifecycle": {
            "status": "EOL",
            "version": "1.30.7",
            "eol_date": "2025-12-01",
            "source": "endoflife.date",
            "scope": "upstream Kubernetes lifecycle; not Microsoft AKS support-plan status",
            "message": "Kubernetes 1.30 reached upstream end of life.",
        },
    }
    result = agent.send_version_lifecycle(state)
    assert result["sent"] is True
    args, _ = agent.notifier.send.call_args
    assert "upstream EOL" in args[0]
    assert "not Microsoft AKS support-plan status" in args[2]["Scope"]
