# TH0EEQHW Helm chart

A chart a Kubernetes házi feladat teljes alkalmazását telepíti: Nginx frontend, Python backend HPA-val és load generator.

| | |
|---|---|
| Chart név | `TH0EEQHW` |
| Chart verzió | `0.1.0` |
| App verzió | `1.0` |
| Release név | `webapp` |
| Namespace | `th0eeq` |

## Tartalom

| Sablon | Erőforrás |
|---|---|
| `templates/python-deployment.yaml` | Deployment `python-backend` |
| `templates/python-service.yaml` | Service `python-backend` (ClusterIP) |
| `templates/python-hpa.yaml` | HorizontalPodAutoscaler `python-hpa` |
| `templates/nginx-deployment.yaml` | Deployment `nginx-frontend` |
| `templates/nginx-service.yaml` | Service `nginx-frontend` (NodePort) |
| `templates/nginx-configmap.yaml` | ConfigMap `nginx-config` |
| `templates/load-generator-deployment.yaml` | Deployment `python-load-generator` |
| `templates/load-generator-configmap.yaml` | ConfigMap `load-generator-config` |
| `templates/_helpers.tpl` | közös címkék (`webapp.labels`) |
| `templates/NOTES.txt` | telepítés után kiírja a frontend címét |
| `files/nginx.conf`, `files/index.html` | az Nginx-fájlok (a Helm csak a chart mappáján belüli fájlokat éri el) |

A namespace nem része a chartnak, azt a `--create-namespace` kapcsoló hozza létre.

## Beállítások (values.yaml)

| Kulcs | Alapérték | Leírás |
|---|---|---|
| `python.image.repository` | `docker.io/szamimate/python-homework` | a backend és a load generator közös image-e |
| `python.image.tag` | `"1.0"` | image-tag |
| `python.replicas` | `2` | kezdő replikaszám |
| `python.service.port` | `8765` | a backend Service portja (RandomPort-1) |
| `python.resources.requests.cpu` / `.memory` | `100m` / `128Mi` | backend request |
| `python.resources.limits.cpu` / `.memory` | `500m` / `256Mi` | backend limit |
| `hpa.minReplicas` | `2` | HPA minimum |
| `hpa.maxReplicas` | `5` | HPA maximum |
| `hpa.targetCPUUtilizationPercentage` | `50` | CPU cél (a request százalékában) |
| `nginx.replicas` | `1` | Nginx replikák |
| `nginx.service.type` | `NodePort` | Service típusa |
| `nginx.service.nodePort` | `31765` | NodePort (RandomPort-2) |
| `nginx.resources.requests.cpu` / `.memory` | `50m` / `64Mi` | Nginx request |
| `nginx.resources.limits.cpu` / `.memory` | `250m` / `128Mi` | Nginx limit |
| `loadGenerator.replicas` | `1` | 0 = a terhelés leállítva |
| `loadGenerator.resources.requests.cpu` / `.memory` | `50m` / `64Mi` | load generator request |
| `loadGenerator.resources.limits.cpu` / `.memory` | `200m` / `128Mi` | load generator limit |
| `loadGenerator.config.requestInterval` | `1` | szünet két köteg között (s) |
| `loadGenerator.config.computeDuration` | `5` | egy számítás hossza (s) |
| `loadGenerator.config.concurrentRequests` | `3` | egyszerre küldött kérések |

Az Nginx és a load generator Pod-sablonjában `checksum/config` annotáció van, ezért ha a ConfigMapjuk tartalma megváltozik, a `helm upgrade` automatikusan újraindítja őket.

## Használat

```bash
# ellenőrzés
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace th0eeq

# telepítés vagy frissítés (a repository gyökeréből)
./deploy.sh

# egy érték felülírása parancssorból
./deploy.sh --set loadGenerator.replicas=0

# a release vizsgálata
helm list -n th0eeq
helm status webapp -n th0eeq
helm get values webapp -n th0eeq --all
helm history webapp -n th0eeq

# eltávolítás
helm uninstall webapp -n th0eeq
```
