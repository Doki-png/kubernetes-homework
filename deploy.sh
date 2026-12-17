#!/usr/bin/env bash
# Installs or upgrades the whole application with Helm: ./deploy.sh
# Extra helm arguments are passed on, e.g.: ./deploy.sh --set loadGenerator.replicas=0
set -euo pipefail

RELEASE="webapp"
NAMESPACE="th0eeq"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CHART_DIR="${SCRIPT_DIR}/helm/webapp"

# 1. is Helm installed?
if ! command -v helm >/dev/null 2>&1; then
    echo "ERROR: helm is not installed or not on the PATH." >&2
    echo "       Install it: https://helm.sh/docs/intro/install/" >&2
    exit 1
fi
echo ">> Helm found: $(helm version --short)"

# 2-3. install if the release does not exist yet, upgrade if it does
if helm status "${RELEASE}" --namespace "${NAMESPACE}" >/dev/null 2>&1; then
    echo ">> Release '${RELEASE}' already exists in '${NAMESPACE}' -> helm upgrade"
    helm upgrade "${RELEASE}" "${CHART_DIR}" --namespace "${NAMESPACE}" "$@"
else
    echo ">> Release '${RELEASE}' does not exist in '${NAMESPACE}' -> helm install"
    # --create-namespace needs the right to create namespaces;
    NS_FLAG=""
    if kubectl auth can-i create namespaces >/dev/null 2>&1; then
        NS_FLAG="--create-namespace"
    else
        echo ">> No permission to create namespaces - using the existing '${NAMESPACE}' namespace"
    fi
    # shellcheck disable=SC2086  # NS_FLAG is empty or one word on purpose
    helm install "${RELEASE}" "${CHART_DIR}" --namespace "${NAMESPACE}" ${NS_FLAG} "$@"
fi

# 5. status of the release
echo
echo ">> helm status ${RELEASE} -n ${NAMESPACE}"
helm status "${RELEASE}" --namespace "${NAMESPACE}"
echo
kubectl get all,hpa,configmap --namespace "${NAMESPACE}"
