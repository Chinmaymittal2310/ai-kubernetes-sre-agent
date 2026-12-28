import json
from prometheus_monitor import collect_metrics
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from ai_diagnosis import (
    get_structured_evidence,
    analyze_structured_evidence,
    investigate_problematic_pods,
    verify_deployment_health
)


class SREState(TypedDict):
    evidence: list
    metrics: dict
    analysis: dict
    investigations: list
    health_status: str


def collect_data(state: SREState):

    print("\n[1] Collecting Kubernetes evidence...")

    evidence = get_structured_evidence()

    print("Collecting Prometheus metrics...")

    metrics = collect_metrics()

    for pod in evidence:

        pod["metrics"] = {
            metric_name: {
                "status": metric_result["status"],
                "data": [
                    item
                    for item in metric_result["data"]
                    if item["pod"] == pod["pod_name"]
                ]
            }
            for metric_name, metric_result in metrics.items()
        }

    return {
        "evidence": evidence,
        "metrics": metrics
    }


def analyze_issue(state: SREState):

    print("\n[2] Analyzing pod health...")

    analysis = analyze_structured_evidence(
        state["evidence"]
    )

    return {"analysis": analysis}


def generate_diagnosis(state: SREState):

    print("\n[3] Investigating problematic pods...")

    investigations = investigate_problematic_pods(
        state["analysis"]
    )

    return {"investigations": investigations}


def verify_health(state: SREState):

    print("\n[4] Verifying deployment health...")

    health_status = verify_deployment_health()

    return {"health_status": health_status}


builder = StateGraph(SREState)

builder.add_node("collect_data", collect_data)
builder.add_node("analyze_issue", analyze_issue)
builder.add_node("generate_diagnosis", generate_diagnosis)
builder.add_node("verify_health", verify_health)

builder.add_edge(START, "collect_data")
builder.add_edge("collect_data", "analyze_issue")
builder.add_edge("analyze_issue", "generate_diagnosis")
builder.add_edge("generate_diagnosis", "verify_health")
builder.add_edge("verify_health", END)

graph = builder.compile()


if __name__ == "__main__":

    result = graph.invoke({
        "evidence": [],
        "metrics": {},
        "analysis": {},
        "investigations": [],
        "health_status": ""
    })

    print("\n========== AI KUBERNETES SRE REPORT ==========")

    analysis = result["analysis"]

    print("\n===== CLUSTER SUMMARY =====")
    print(f"Total pods: {analysis['total_pods']}")
    print(f"Healthy pods: {analysis['summary']['healthy']}")
    print(f"Problematic pods: {analysis['summary']['problematic']}")
    print(f"Completed pods: {analysis['summary']['completed']}")

    print("\n===== HEALTHY PODS =====")

    for pod in analysis["healthy_pods"]:
        print(f"{pod['pod_name']}: HEALTHY")

    print("\n===== POD INVESTIGATIONS =====")

    if not result["investigations"]:
        print("No problematic pods found.")

    for investigation in result["investigations"]:

        print(f"\nPod: {investigation['pod_name']}")
        print(f"Status: {investigation['health_status']}")

        print("\nCONFIRMED FINDINGS:")

        for container in investigation[
            "confirmed_findings"
        ]["container_findings"]:

            print(f"\nContainer: {container['container_name']}")

            for observation in container["observations"]:
                print(f"- {observation}")

        if investigation["investigation_error"]:

            print("\nInvestigation error:")
            print(investigation["investigation_error"])

        else:

            print("\nAI DIAGNOSIS (UNVERIFIED):")
            print(investigation["ai_diagnosis"])

            print("\nValidation status:")
            print(investigation["validation_status"])

    print("\n===== DEPLOYMENT HEALTH STATUS =====")
    print(result["health_status"])

    print("\n===== PROMETHEUS METRICS =====")

    print(json.dumps(result["metrics"], indent=4))