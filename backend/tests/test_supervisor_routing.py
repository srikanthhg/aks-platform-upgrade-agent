from graph.routing import after_supervisor, after_validation


def test_validation_failure_stops_before_advisor_and_supervisor():
    assert after_validation({"validation": {"status": "FAIL"}}) == "stop"


def test_supervisor_stop_decision_stops_before_report_or_upgrade():
    assert after_supervisor({"supervisor": {"decision": "STOP"}}) == "stop"


def test_supervisor_continue_only_routes_to_pre_report():
    assert after_supervisor({"supervisor": {"decision": "CONTINUE"}}) == "pre_report"


def test_supervisor_missing_or_unavailable_decision_fails_closed():
    assert after_supervisor({"supervisor": {"status": "UNAVAILABLE"}}) == "stop"
    assert after_supervisor({}) == "stop"


def test_supervisor_cannot_override_validation_failure():
    state = {"error": None, "validation": {"status": "FAIL"}, "supervisor": {"decision": "CONTINUE"}}
    assert after_validation(state) == "stop"
