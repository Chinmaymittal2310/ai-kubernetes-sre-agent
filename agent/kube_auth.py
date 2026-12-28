import os
from kubernetes import config


def load_kubernetes_config():

    if os.getenv("KUBERNETES_SERVICE_HOST"):

        config.load_incluster_config()

        print("Kubernetes authentication: In-cluster ServiceAccount")

    else:

        config.load_kube_config(context="minikube")

        print("Kubernetes authentication: Local kubeconfig")
