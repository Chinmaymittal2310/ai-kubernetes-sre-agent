from kube_auth import load_kubernetes_config

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException


NAMESPACE = "sre-agent"


def connect_to_cluster():
    try:
        load_kubernetes_config()
        print("Connected to Kubernetes cluster successfully!\n")
        return client.CoreV1Api()
    except Exception as error:
        print(f"Connection failed: {error}")
        return None


def investigate_pod(v1, pod):
    pod_name = pod.metadata.name

    print(f"\n{'=' * 55}")
    print(f"INVESTIGATING: {pod_name}")
    print(f"Pod phase: {pod.status.phase}")

    for container_status in (pod.status.container_statuses or []):
        waiting = container_status.state.waiting

        if waiting:
            print(f"Container issue: {waiting.reason}")
            print(f"Error details: {waiting.message}")

    print("\nKUBERNETES EVENTS:")

    try:
        events = v1.list_namespaced_event(
            namespace=NAMESPACE,
            field_selector=f"involvedObject.name={pod_name}"
        )

        for event in events.items:
            print(f"Reason: {event.reason}")
            print(f"Type: {event.type}")
            print(f"Message: {event.message}")
            print("-" * 40)

    except ApiException as error:
        print(f"Unable to retrieve events: {error}")


def monitor_pods():
    v1 = connect_to_cluster()

    if v1 is None:
        return

    pods = v1.list_namespaced_pod(namespace=NAMESPACE)

    print("KUBERNETES SRE AGENT")
    print("=" * 55)

    for pod in pods.items:
        container_statuses = pod.status.container_statuses or []

        ready = (
            len(container_statuses) > 0
            and all(c.ready for c in container_statuses)
        )

        if pod.status.phase != "Running" or not ready:
            investigate_pod(v1, pod)
        else:
            print(f"HEALTHY: {pod.metadata.name}")


if __name__ == "__main__":
    monitor_pods()

