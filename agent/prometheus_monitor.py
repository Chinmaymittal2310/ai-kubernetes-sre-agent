import json
import os
import requests


PROMETHEUS_URL = os.getenv(
    "PROMETHEUS_URL",
    "http://localhost:9090"
)

NAMESPACE = "sre-agent"


# Execute a Prometheus query

def query_prometheus(query):

    response = requests.get(
        f"{PROMETHEUS_URL}/api/v1/query",
        params={"query": query},
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if data["status"] != "success":
        raise RuntimeError(
            data.get("error", "Prometheus query failed")
        )

    return data["data"]["result"]


# Collect Kubernetes performance metrics

def collect_metrics():

    queries = {
        "cpu_usage_cores": f"""
            sum by (pod) (
                rate(container_cpu_usage_seconds_total{{
                    namespace="{NAMESPACE}",
                    container!="",
                    container!="POD"
                }}[5m])
            )
        """,

        "memory_usage_mib": f"""
            sum by (pod) (
                container_memory_working_set_bytes{{
                    namespace="{NAMESPACE}",
                    container!="",
                    container!="POD"
                }}
            ) / 1024 / 1024
        """,

        "container_restarts": f"""
            kube_pod_container_status_restarts_total{{
                namespace="{NAMESPACE}"
            }}
        """,

        "crashloopbackoff": f"""
            kube_pod_container_status_waiting_reason{{
                namespace="{NAMESPACE}",
                reason="CrashLoopBackOff"
            }} == 1
        """
    }

    metrics = {}

    for metric_name, query in queries.items():

        try:

            results = query_prometheus(query)

            metrics[metric_name] = {
                "status": "SUCCESS" if results else "NO_DATA",
                "data": [
                    {
                        "pod": item["metric"].get("pod"),
                        "container": item["metric"].get("container"),
                        "timestamp": item["value"][0],
                        "value": float(item["value"][1])
                    }
                    for item in results
                ]
            }

        except Exception as error:

            metrics[metric_name] = {
                "status": "FAILED",
                "error": str(error),
                "data": []
            }

    return metrics


if __name__ == "__main__":

    print("\n===== PROMETHEUS METRICS =====\n")

    metrics = collect_metrics()

    print(json.dumps(metrics, indent=4))
