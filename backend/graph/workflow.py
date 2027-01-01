from langgraph.graph import END, START, StateGraph
from graph.checkpointer import checkpointer
from graph.state import AKSUpgradeState
from graph.nodes import discovery_node, version_lifecycle_notification_node, validation_node, ai_advisor_node, supervisor_node, pre_report_node, validation_notification_node, approval_notification_node, approval_node, started_notification_node, upgrade_node, post_report_node, final_notification_node, stop_node, complete_node
from graph.routing import after_discovery, after_validation, after_supervisor, after_validation_notification, after_approval, after_upgrade, after_final


def build_workflow():
    graph = StateGraph(AKSUpgradeState)
    nodes = {
        'discovery': discovery_node,
        'version_lifecycle_notice': version_lifecycle_notification_node,
        'validation': validation_node,
        'ai_advisor': ai_advisor_node,
        'supervisor': supervisor_node,
        'pre_report': pre_report_node,
        'validation_notice': validation_notification_node,
        'approval_notice': approval_notification_node,
        'approval': approval_node,
        'started': started_notification_node,
        'upgrade': upgrade_node,
        'post_report': post_report_node,
        'final_notice': final_notification_node,
        'stop': stop_node,
        'complete': complete_node,
    }
    for name, node in nodes.items():
        graph.add_node(name, node)

    graph.add_edge(START, 'discovery')
    graph.add_conditional_edges('discovery', after_discovery, {'validation': 'version_lifecycle_notice', 'stop': 'stop'})
    graph.add_edge('version_lifecycle_notice', 'validation')
    graph.add_conditional_edges('validation', after_validation, {'ai_advisor': 'ai_advisor', 'stop': 'stop'})
    graph.add_edge('ai_advisor', 'supervisor')
    graph.add_conditional_edges('supervisor', after_supervisor, {'pre_report': 'pre_report', 'stop': 'stop'})
    graph.add_edge('pre_report', 'validation_notice')
    graph.add_conditional_edges('validation_notice', after_validation_notification, {'started': 'started', 'approval_notice': 'approval_notice', 'stop': 'stop'})
    graph.add_edge('approval_notice', 'approval')
    graph.add_conditional_edges('approval', after_approval, {'started': 'started', 'stop': 'stop'})
    graph.add_edge('started', 'upgrade')
    graph.add_conditional_edges('upgrade', after_upgrade, {'post_report': 'post_report'})
    graph.add_edge('post_report', 'final_notice')
    graph.add_conditional_edges('final_notice', after_final, {'complete': 'complete', 'stop': 'stop'})
    graph.add_edge('complete', END)
    graph.add_edge('stop', END)
    return graph.compile(checkpointer=checkpointer)


aks_upgrade_graph = build_workflow()
