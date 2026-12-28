from kube_auth import load_kubernetes_config
from datetime import datetime, timezone
from pathlib import Path
from kubernetes.client.exceptions import ApiException
import json

from kubernetes import client, config


ALLOWED_NAMESPACE = "sre-agent"
ALLOWED_DEPLOYMENT = "crash-demo"
ALLOWED_CONTAINER = "busybox"

EXPECTED_COMMAND = [
    "/bin/sh",
    "-c",
    "echo 'ERROR: Database connection failed'; exit 1"
]

REMEDIATION_COMMAND = [
    "/bin/sh",
    "-c",
    "sleep 3600"
]


def generate_remediation_plan():

    load_kubernetes_config()

    apps_api = client.AppsV1Api()

    deployment = apps_api.read_namespaced_deployment(
        name=ALLOWED_DEPLOYMENT,
        namespace=ALLOWED_NAMESPACE
    )

    containers = deployment.spec.template.spec.containers

    target_container = next(
        (
            container
            for container in containers
            if container.name == ALLOWED_CONTAINER
        ),
        None
    )

    if target_container is None:

        return {
            "status": "REJECTED",
            "reason": "Expected container not found."
        }

    if target_container.command != EXPECTED_COMMAND:

        return {
            "status": "REJECTED",
            "reason": "Container command does not match the expected demo failure."
        }

    if target_container.image not in ["busybox", "busybox:latest"]:

        return {
            "status": "REJECTED",
            "reason": "Unexpected container image."
        }

    desired_replicas = deployment.spec.replicas or 0
    ready_replicas = deployment.status.ready_replicas or 0

    if desired_replicas != 1 or ready_replicas != 0:

        return {
            "status": "REJECTED",
            "reason": "Deployment is not in the expected demo failure state."
        }

    return {
        "action": "FIX_DEMO_CONTAINER_COMMAND",
        "namespace": ALLOWED_NAMESPACE,
        "deployment": ALLOWED_DEPLOYMENT,
        "container": ALLOWED_CONTAINER,
        "deployment_uid": deployment.metadata.uid,
        "resource_version": deployment.metadata.resource_version,
        "current_command": target_container.command,
        "proposed_command": REMEDIATION_COMMAND,
        "desired_replicas": desired_replicas,
        "ready_replicas": ready_replicas,
        "reason": "Container startup command explicitly exits with code 1.",
        "expected_result": "Demo container remains running for one hour.",
        "approval_required": True,
        "executed": False,
        "status": "PENDING_APPROVAL"
    }

AUDIT_FILE = (
    Path(__file__).resolve().parent.parent
    / "logs"
    / "remediation_audit.jsonl"
)


def write_audit_log(event):

    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **event
    }

    with AUDIT_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record) + "\n")


def execute_remediation(plan, approved=False):

    if approved is not True:

        result = {
            "status": "REJECTED",
            "reason": "Human approval was not provided.",
            "executed": False
        }

        write_audit_log(result)

        return result

    # Revalidate the current deployment

    current_plan = generate_remediation_plan()

    if current_plan.get("status") != "PENDING_APPROVAL":

        return {
            "status": "REJECTED",
            "reason": "Deployment no longer matches the expected state.",
            "executed": False
        }

    if current_plan != plan:

        return {
            "status": "REJECTED",
            "reason": "Deployment changed after plan generation.",
            "executed": False
        }

    config.load_kube_config(context="minikube")

    apps_api = client.AppsV1Api()

    # Fixed, allowlisted remediation patch

    patch = {
        "metadata": {
            "uid": plan["deployment_uid"],
            "resourceVersion": plan["resource_version"]
        },
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": ALLOWED_CONTAINER,
                            "command": REMEDIATION_COMMAND
                        }
                    ]
                }
            }
        }
    }

    try:

        # Validate the patch without changing Kubernetes

        apps_api.patch_namespaced_deployment(
            name=ALLOWED_DEPLOYMENT,
            namespace=ALLOWED_NAMESPACE,
            body=patch,
            dry_run="All"
        )

        print("Server-side dry run passed.")

    except ApiException as error:

        result = {
            "status": "DRY_RUN_FAILED",
            "reason": str(error),
            "executed": False
        }

        write_audit_log(result)

        return result

    # Record the approved execution attempt

    write_audit_log({
        "status": "EXECUTION_STARTED",
        "action": plan["action"],
        "deployment": ALLOWED_DEPLOYMENT,
        "namespace": ALLOWED_NAMESPACE,
        "approved": True
    })

    try:

        # Apply the approved remediation

        deployment = apps_api.patch_namespaced_deployment(
            name=ALLOWED_DEPLOYMENT,
            namespace=ALLOWED_NAMESPACE,
            body=patch
        )

        result = {
            "status": "EXECUTED",
            "action": plan["action"],
            "namespace": ALLOWED_NAMESPACE,
            "deployment": ALLOWED_DEPLOYMENT,
            "generation": deployment.metadata.generation,
            "executed": True,
            "recovery_verified": False
        }

    except Exception as error:

        result = {
            "status": "EXECUTION_UNCONFIRMED",
            "reason": str(error),
            "executed": None,
            "recovery_verified": False
        }

    write_audit_log(result)

    return result


def verify_remediation():

    load_kubernetes_config()

    apps_api = client.AppsV1Api()

    deployment = apps_api.read_namespaced_deployment(
        name=ALLOWED_DEPLOYMENT,
        namespace=ALLOWED_NAMESPACE
    )

    desired = deployment.spec.replicas or 0
    ready = deployment.status.ready_replicas or 0
    available = deployment.status.available_replicas or 0
    updated = deployment.status.updated_replicas or 0

    observed_generation = (
        deployment.status.observed_generation or 0
    )

    generation = deployment.metadata.generation

    command_verified = any(
        container.name == ALLOWED_CONTAINER
        and container.command == REMEDIATION_COMMAND
        for container in deployment.spec.template.spec.containers
    )

    recovered = (
        desired == 1
        and ready == desired
        and available == desired
        and updated == desired
        and observed_generation >= generation
        and command_verified
    )

    result = {
        "deployment": ALLOWED_DEPLOYMENT,
        "namespace": ALLOWED_NAMESPACE,
        "desired_replicas": desired,
        "ready_replicas": ready,
        "available_replicas": available,
        "updated_replicas": updated,
        "command_verified": command_verified,
        "recovery_verified": recovered,
        "status": "RECOVERED" if recovered else "NOT_RECOVERED"
    }

    write_audit_log(result)

    return result

if __name__ == "__main__":

    print("\n===== REMEDIATION PLAN =====\n")

    plan = generate_remediation_plan()

    print(json.dumps(plan, indent=4))

    if plan.get("status") == "PENDING_APPROVAL":

        print("\n===== HUMAN APPROVAL REQUIRED =====\n")

        print("Deployment:", plan["deployment"])
        print("Namespace:", plan["namespace"])
        print("Current command:", plan["current_command"])
        print("Proposed command:", plan["proposed_command"])

        approval = input(
            "\nType APPROVE to authorize remediation: "
        ).strip()

        result = execute_remediation(
            plan,
            approved=(approval == "APPROVE")
        )

        print("\n===== EXECUTION RESULT =====\n")

        print(json.dumps(result, indent=4))