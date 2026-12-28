from kube_auth import load_kubernetes_config
import json
import textwrap

from google import genai
from kubernetes import client, config


# ==========================================================
# CONFIGURATION
# ==========================================================

NAMESPACE = "sre-agent"
GEMINI_MODEL = "gemini-3.5-flash-lite"


# ==========================================================
# 1. KUBERNETES EVIDENCE COLLECTION
# ==========================================================

def get_structured_evidence():

    load_kubernetes_config()
    v1 = client.CoreV1Api()

    pods = v1.list_namespaced_pod(namespace=NAMESPACE)

    evidence = []

    for pod in pods.items:

        pod_data = {
            "pod_name": pod.metadata.name,
            "namespace": pod.metadata.namespace,
            "phase": pod.status.phase,
            "containers": [],
            "events": [],
            "event_collection_error": None
        }

        container_specs = {
            spec.name: spec
            for spec in pod.spec.containers
        }

        for container in pod.status.container_statuses or []:

            spec = container_specs.get(container.name)

            container_data = {
                "name": container.name,
                "image": container.image,
                "configured_image": spec.image if spec else None,
                "command": spec.command if spec else None,
                "args": spec.args if spec else None,
                "ready": container.ready,
                "restart_count": container.restart_count,
                "waiting_reason": None,
                "waiting_message": None,
                "current_exit_code": None,
                "current_termination_reason": None,
                "previous_exit_code": None,
                "previous_termination_reason": None,
                "previous_termination_message": None,
                "previous_logs": None,
                "log_collection_error": None
            }

            # Current waiting state

            if container.state and container.state.waiting:

                waiting = container.state.waiting

                container_data["waiting_reason"] = waiting.reason
                container_data["waiting_message"] = waiting.message

            # Current termination state

            if container.state and container.state.terminated:

                terminated = container.state.terminated

                container_data["current_exit_code"] = (
                    terminated.exit_code
                )

                container_data["current_termination_reason"] = (
                    terminated.reason
                )

            # Previous termination state

            if container.last_state and container.last_state.terminated:

                previous = container.last_state.terminated

                container_data["previous_exit_code"] = (
                    previous.exit_code
                )

                container_data["previous_termination_reason"] = (
                    previous.reason
                )

                container_data["previous_termination_message"] = (
                    previous.message
                )

                # Collect previous container logs

                if container.restart_count > 0:

                    try:

                        previous_logs = v1.read_namespaced_pod_log(
                            name=pod.metadata.name,
                            namespace=pod.metadata.namespace,
                            container=container.name,
                            previous=True,
                            tail_lines=50
                        )

                        container_data["previous_logs"] = previous_logs

                    except Exception as error:

                        container_data["log_collection_error"] = str(
                            error
                        )

            pod_data["containers"].append(container_data)

        # Collect Kubernetes events

        try:

            events = v1.list_namespaced_event(
                namespace=pod.metadata.namespace,
                field_selector=(
                    f"involvedObject.uid={pod.metadata.uid}"
                )
            )

            for event in events.items:

                event_data = {
                    "type": event.type,
                    "reason": event.reason,
                    "message": event.message,
                    "count": event.count,
                    "first_timestamp": (
                        str(event.first_timestamp)
                        if event.first_timestamp else None
                    ),
                    "last_timestamp": (
                        str(event.last_timestamp)
                        if event.last_timestamp else None
                    )
                }

                pod_data["events"].append(event_data)

        except Exception as error:

            pod_data["event_collection_error"] = str(error)

        evidence.append(pod_data)

    return evidence


# ==========================================================
# 2. POD HEALTH CLASSIFICATION
# ==========================================================

def classify_pod_health(pod):

    phase = pod["phase"]
    containers = pod["containers"]

    if phase == "Succeeded":
        return "COMPLETED"

    if phase == "Failed":
        return "UNHEALTHY"

    if phase == "Unknown":
        return "UNKNOWN"

    failure_reasons = {
        "CrashLoopBackOff",
        "ImagePullBackOff",
        "ErrImagePull",
        "CreateContainerConfigError",
        "CreateContainerError",
        "RunContainerError"
    }

    for container in containers:

        if container["waiting_reason"] in failure_reasons:
            return "UNHEALTHY"

        exit_code = container["current_exit_code"]

        if exit_code is not None and exit_code != 0:
            return "UNHEALTHY"

    if phase == "Pending":
        return "PENDING"

    if not containers:
        return "UNKNOWN"

    for container in containers:

        if not container["ready"]:
            return "NOT_READY"

    if phase == "Running":
        return "HEALTHY"

    return "UNKNOWN"


# ==========================================================
# 3. STRUCTURED EVIDENCE ANALYSIS
# ==========================================================

def analyze_structured_evidence(evidence):

    analysis = {
        "total_pods": len(evidence),
        "healthy_pods": [],
        "problematic_pods": [],
        "completed_pods": []
    }

    for pod in evidence:

        health = classify_pod_health(pod)

        pod_result = {
            **pod,
            "health_status": health
        }

        if health == "HEALTHY":

            analysis["healthy_pods"].append(pod_result)

        elif health == "COMPLETED":

            analysis["completed_pods"].append(pod_result)

        else:

            analysis["problematic_pods"].append(pod_result)

    analysis["summary"] = {
        "healthy": len(analysis["healthy_pods"]),
        "problematic": len(analysis["problematic_pods"]),
        "completed": len(analysis["completed_pods"])
    }

    return analysis


# ==========================================================
# 4. GENERATE CONFIRMED TECHNICAL FINDINGS
# ==========================================================

def generate_confirmed_findings(pod):

    findings = {
        "pod_name": pod["pod_name"],
        "namespace": pod["namespace"],
        "phase": pod["phase"],
        "health_status": classify_pod_health(pod),
        "container_findings": []
    }

    for container in pod["containers"]:

        container_findings = {
            "container_name": container["name"],
            "observations": []
        }

        observations = container_findings["observations"]

        if not container["ready"]:

            observations.append(
                "Container is not ready."
            )

        if container["restart_count"] > 0:

            observations.append(
                f"Container restart count: "
                f"{container['restart_count']}."
            )

        if container["waiting_reason"]:

            observations.append(
                f"Current waiting reason: "
                f"{container['waiting_reason']}."
            )

        if container["current_exit_code"] is not None:

            observations.append(
                f"Current exit code: "
                f"{container['current_exit_code']}."
            )

        if container["previous_exit_code"] is not None:

            observations.append(
                f"Previous exit code: "
                f"{container['previous_exit_code']}."
            )

        if container["previous_termination_reason"]:

            observations.append(
                f"Previous termination reason: "
                f"{container['previous_termination_reason']}."
            )

        if container["command"]:

            observations.append(
                f"Configured startup command: "
                f"{container['command']}"
            )

        if container["args"]:

            observations.append(
                f"Configured startup arguments: "
                f"{container['args']}"
            )

        if container["previous_logs"]:

            observations.append(
                f"Previous container logs: "
                f"{container['previous_logs']}"
            )

        if container["log_collection_error"]:

            observations.append(
                "Previous container logs could not be collected."
            )

        findings["container_findings"].append(
            container_findings
        )

    return findings


# ==========================================================
# 5. GEMINI AI DIAGNOSIS
# ==========================================================

def ask_ai(evidence):

    prompt = textwrap.dedent(f"""
        You are an AI Kubernetes SRE assistant.

        The Python diagnostic engine is the authoritative
        source for Kubernetes health and status.

        KUBERNETES EVIDENCE AND PYTHON FINDINGS:
        {evidence}

        YOUR TASK:
        Analyze the supplied Kubernetes evidence and application logs.

        STRICT RULES:
        1. Use only the supplied evidence.
        2. Analyze application log messages, not just Kubernetes events.
        3. Identify actual error messages and explain their meaning.
        4. Do not assume an underlying cause that logs do not prove.
        5. Clearly distinguish confirmed facts from possible causes.
        6. If logs are empty or unavailable, explicitly say so.
        7. Do not describe a Running pod as necessarily healthy.
        8. Do not claim a Deployment has a Healthy phase.
        9. Never invent errors, logs, metrics, or infrastructure.
        10. Do not recommend restarting, deleting, or modifying
            resources automatically.
        11. Do not generate YAML or Kubernetes commands.
        12. Never expose credentials, tokens, or passwords.
        13. Treat each pod as a separate investigation.
        14. Associate every container log only with the pod
            under which it appears in the supplied evidence.
        15. Never transfer an error message from one pod to another.
        16. If a pod has no application logs, explicitly state
            that no application logs were provided for that pod.
        17. Do not claim that a container failed to start if
            evidence shows that it started and subsequently terminated.

        Use these sections:

        ## CURRENT STATUS
        ## APPLICATION LOG ANALYSIS
        ## ROOT CAUSE
        ## POSSIBLE CAUSES
        ## RECOMMENDATION

        In ROOT CAUSE, explain only what the evidence confirms.
        In POSSIBLE CAUSES, list reasonable explanations that
        still need investigation.
        If no application logs are available, say so.

    """).strip()

    gemini_client = genai.Client()

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt
    )

    return response.text


# ==========================================================
# 6. AI RESPONSE STRUCTURE VALIDATION
# ==========================================================

def validate_ai_diagnosis(diagnosis):

    validation = {
        "status": "UNVERIFIED",
        "checks_passed": [],
        "issues": [],
        "facts_verified": False
    }

    if not isinstance(diagnosis, str) or not diagnosis.strip():

        validation["status"] = "FAILED"

        validation["issues"].append(
            "AI diagnosis is empty or invalid."
        )

        return validation

    validation["checks_passed"].append(
        "AI response is not empty."
    )

    required_sections = [
        "## CURRENT STATUS",
        "## APPLICATION LOG ANALYSIS",
        "## ROOT CAUSE",
        "## POSSIBLE CAUSES",
        "## RECOMMENDATION"
    ]

    for section in required_sections:

        if section in diagnosis:

            validation["checks_passed"].append(
                f"Section found: {section}"
            )

        else:

            validation["issues"].append(
                f"Missing section: {section}"
            )

    if validation["issues"]:

        validation["status"] = "FAILED"

    else:

        validation["status"] = "STRUCTURE_VALID"

    return validation


# ==========================================================
# 7. INDIVIDUAL POD INVESTIGATION
# ==========================================================

def investigate_problematic_pods(analysis):

    investigations = []

    for pod in analysis["problematic_pods"]:

        print(f"\nInvestigating pod: {pod['pod_name']}")

        confirmed_findings = generate_confirmed_findings(pod)

        investigation = {
            "pod_name": pod["pod_name"],
            "namespace": pod["namespace"],
            "health_status": pod["health_status"],
            "confirmed_findings": confirmed_findings,
            "ai_diagnosis": None,
            "validation": None,
            "validation_status": "NOT_VALIDATED",
            "investigation_error": None
        }

        try:

            ai_input = {
                "kubernetes_evidence": pod,
                "confirmed_findings": confirmed_findings
            }

            pod_evidence = json.dumps(
                ai_input,
                indent=4
            )

            diagnosis = ask_ai(pod_evidence)

            investigation["ai_diagnosis"] = diagnosis

            validation = validate_ai_diagnosis(diagnosis)

            investigation["validation"] = validation

            investigation["validation_status"] = (
                validation["status"]
            )

        except Exception as error:

            investigation["investigation_error"] = str(error)

        investigations.append(investigation)

    return investigations


# ==========================================================
# 8. DEPLOYMENT HEALTH VERIFICATION
# ==========================================================

def verify_deployment_health():

    try:

        load_kubernetes_config()

        apps_v1 = client.AppsV1Api()

        deployments = apps_v1.list_namespaced_deployment(
            namespace=NAMESPACE
        )

        if not deployments.items:

            return (
                "UNKNOWN: No deployments found in the namespace."
            )

        results = []
        all_healthy = True

        print("\n===== DEPLOYMENT HEALTH CHECK =====")

        for deployment in deployments.items:

            name = deployment.metadata.name

            desired = deployment.spec.replicas or 0
            ready = deployment.status.ready_replicas or 0
            available = deployment.status.available_replicas or 0
            updated = deployment.status.updated_replicas or 0

            generation = deployment.metadata.generation

            observed = (
                deployment.status.observed_generation or 0
            )

            image_list = [
                container.image
                for container in
                deployment.spec.template.spec.containers
            ]

            healthy = (
                observed >= generation
                and ready == desired
                and available == desired
                and updated == desired
            )

            print(f"\nDeployment: {name}")
            print(f"Images: {', '.join(image_list)}")
            print(f"Desired replicas: {desired}")
            print(f"Ready replicas: {ready}")
            print(f"Available replicas: {available}")
            print(f"Updated replicas: {updated}")

            if healthy:

                status = "HEALTHY"

            else:

                all_healthy = False

                if observed < generation or updated < desired:

                    status = "RECOVERING"

                else:

                    status = "UNHEALTHY"

            results.append(f"{name}: {status}")

            print(f"Status: {status}")

        if all_healthy:

            summary = (
                f"HEALTHY: All {len(deployments.items)} "
                "deployments have their desired replicas ready."
            )

        else:

            summary = (
                "ATTENTION REQUIRED: One or more deployments "
                "are not fully healthy."
            )

        return summary + "\n" + "\n".join(results)

    except Exception as error:

        return (
            f"UNKNOWN: Unable to verify deployment health: {error}"
        )
