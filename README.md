# Kubernetes házi feladat – TH0EEQ

Többkomponensű cloud native alkalmazás: Nginx frontend, Python backend, load generator és HPA, Helm charttal telepítve.

| | |
|---|---|
| Hallgató | [Név] |
| Neptun-kód | TH0EEQ |
| Kubernetes namespace | `th0eeq` |
| Python Service port (RandomPort-1) | `8765` |
| Nginx NodePort (RandomPort-2) | `31765` |
| Python image | `docker.io/szamimate/python-homework:1.0` (frissítés után `:2.0`) |
| Helm chart / release | `TH0EEQHW` (`helm/webapp`) / `webapp` |

## Tartalom

- [Repository szerkezete](#repository-szerkezete)
- [1. Az alkalmazás áttekintése (Application overview)](#1-az-alkalmazás-áttekintése-application-overview)
- [2. Architektúra (Architecture)](#2-architektúra-architecture)
- [3. Docker image készítése (Docker image creation)](#3-docker-image-készítése-docker-image-creation)
- [4. Telepítés Kubernetes manifestekkel (Kubernetes deployment)](#4-telepítés-kubernetes-manifestekkel-kubernetes-deployment)
- [5. Terhelésgenerálás (Load generation)](#5-terhelésgenerálás-load-generation)
- [6. Erőforrás-kezelés (Resource management)](#6-erőforrás-kezelés-resource-management)
- [7. HPA](#7-hpa)
- [8. Hibatűrés (Fault tolerance)](#8-hibatűrés-fault-tolerance)
- [9. Helm](#9-helm)
- [10. Teszteredmények (Test results)](#10-teszteredmények-test-results)

## Repository szerkezete

```
kubernetes-homework/
├── python-app/
│   ├── app.py
│   ├── Dockerfile
│   └── requirements.txt
├── nginx/
│   ├── index.html
│   └── nginx.conf
├── k8s/                          # a Helm előtti, kézi YAML manifestek
│   ├── python-deployment.yaml
│   ├── python-service.yaml
│   ├── python-hpa.yaml
│   ├── nginx-configmap.yaml
│   ├── nginx-deployment.yaml
│   ├── nginx-service.yaml
│   ├── load-generator-configmap.yaml
│   ├── load-generator-deployment.yaml
│   └── experiments/              # alacsony / közepes / magas terhelés
│       ├── lg-low.yaml
│       ├── lg-medium.yaml
│       └── lg-high.yaml
├── helm/
│   └── webapp/
│       ├── Chart.yaml
│       ├── values.yaml
│       ├── templates/
│       ├── files/                # az nginx.conf és index.html másolata a chart számára
│       └── README.md
├── results/                      # mentett terminálkimenetek (pl. hpa-log.txt)
├── screenshots/                  # KEP-01.png … KEP-29B.png
├── deploy.sh
├── README.md
└── README.txt                    # a 7.3-as kérdések válaszai
```

---

## 1. Az alkalmazás áttekintése (Application overview)

Az alkalmazás három komponensből áll, és mind a th0eeq namespace-ben fut:

| Komponens | Kubernetes erőforrások | Replika | Feladat |
|---|---|---|---|
| Nginx frontend | Deployment `nginx-frontend`, NodePort Service (80:31765), ConfigMap `nginx-config` | 1 | HTML oldal kiszolgálása, `/api/*` és `/health` továbbítása a backendnek |
| Python backend | Deployment `python-backend`, ClusterIP Service (8765 → 5000), HPA `python-hpa` | 2–5 | REST API és CPU-igényes számítás |
| Load generator | Deployment `python-load-generator`, ConfigMap `load-generator-config` | 1 | Állítható terhelés a `/api/compute` végponton |

A backend végpontjai:

| Végpont | Válasz |
|---|---|
| `/api/message` | `{"message": "Hello from Python!", "application": "Kubernetes homework"}` |
| `/api/info` | a Pod neve (`hostname`) és a verzió (`version`) |
| `/api/compute?seconds=N` | N másodpercig prímszámokat számol (alapból 5, legfeljebb 15) |
| `/health` | `{"status": "ok"}`, ezt használják a probe-ok |

A backend és a load generator ugyanabból a Docker image-ből fut, a szerepet az `APP_MODE` környezeti változó dönti el (`server` vagy `load-generator`).

## 2. Architektúra (Architecture)

![KEP-01 – az alkalmazás architektúrája](screenshots/KEP-01.png)

*1. kép: Az alkalmazás felépítése (3 komponens, 8 Kubernetes erőforrás).*

A kommunikáció:

- A böngésző a NodePorton (`http://<NODE-IP>:31765`) éri el az Nginxet.
- Az Nginx a `/api/` és `/health` kéréseket a `http://python-backend:8765` címre továbbítja.
- A load generator szintén a `http://python-backend:8765` Service-t hívja, nem az Nginxet.
- A python-backend ClusterIP Service osztja el a kéréseket a 2–5 backend Pod között, a Podok számát a HPA állítja.
- Pod IP-címet sehol nem használok, csak Service neveket.

### Futtatási környezet

Az oktatói klaszteren nem volt elég szabad CPU (a Podok Pending állapotban maradtak, „Insufficient cpu”), ezért a feladatot egy saját, egy node-os k3s klaszteren csináltam meg (Ubuntu 24.04 VM, k3s v1.37.3+k3s1, Helm v3.22.2, beépített metrics-server). A feladatleírás ezt megengedi.

![KEP-02A – szerveroldali dry-run az oktatói klaszteren](screenshots/KEP-02A.png)
![KEP-02B – kubectl apply az oktatói klaszteren](screenshots/KEP-02B.png)

*2. kép: Az első próbálkozás az oktatói klaszteren: a dry-run és az apply lefutott, de a Podok CPU hiányában nem indultak el.*

![KEP-03 – saját klaszter és mappaszerkezet](screenshots/KEP-03.png)

*3. kép: A saját klaszter (`kubectl get nodes -o wide`, `helm version`) és a projekt mappaszerkezete (`tree`).*

## 3. Docker image készítése (Docker image creation)

A `python-app/Dockerfile` a `python:3.12-slim` image-re épül, telepíti a `requirements.txt` csomagjait (flask, waitress, requests), és nem root felhasználóként futtatja az appot.

Az image építése és feltöltése Docker Hubra:

```bash
cd python-app
docker build -t docker.io/szamimate/python-homework:1.0 .
docker push docker.io/szamimate/python-homework:1.0
```

Windowson (Docker Desktop) a klaszter architektúrájához kellett a platform megadása:

```powershell
docker build --platform linux/amd64 -t docker.io/szamimate/python-homework:1.0 .
docker push docker.io/szamimate/python-homework:1.0
```

Gyors helyi próba:

```bash
docker run --rm -p 5000:5000 docker.io/szamimate/python-homework:1.0
curl http://localhost:5000/api/info
```

![KEP-04A – docker images](screenshots/KEP-04A.png)
![KEP-04B – docker build](screenshots/KEP-04B.png)
![KEP-04C – docker push](screenshots/KEP-04C.png)

*4. kép: Az elkészült image (46,1 MB), a build kimenete és a feltöltés Docker Hubra.*

## 4. Telepítés Kubernetes manifestekkel (Kubernetes deployment)

Az Nginx ConfigMapot a két forrásfájlból generáltam, így azok egy helyen, az `nginx/` mappában maradnak:

```bash
kubectl create configmap nginx-config \
  --from-file=nginx/index.html --from-file=nginx/nginx.conf \
  -n th0eeq --dry-run=client -o yaml > k8s/nginx-configmap.yaml
```

![KEP-05 – a generált nginx-config ConfigMap](screenshots/KEP-05.png)

*5. kép: A generált ConfigMap eleje és a fontos sorai (index.html, nginx.conf, proxy_pass, namespace).*

Telepítés és ellenőrzés:

```bash
kubectl apply -f k8s/ -n th0eeq
kubectl rollout status deployment/python-backend -n th0eeq
kubectl get all,hpa,configmap -n th0eeq -o wide
```

Fontosabb beállítások:

- Backend: 2 kezdő replika, readiness és liveness probe a `/health`-en, rolling update `maxSurge: 1`, `maxUnavailable: 0`, `preStop: sleep 3`.
- Nginx: a ConfigMap két kötetként van csatolva (`/etc/nginx/conf.d/default.conf` és `/usr/share/nginx/html`).
- Load generator: ugyanaz az image, `APP_MODE=load-generator`, a beállításokat `envFrom`-mal kapja a ConfigMapból.
- Minden komponensnek saját `app` címkéje van, így a Service és a HPA csak a backend Podokat látja.

![KEP-06A – kubectl apply](screenshots/KEP-06A.png)
![KEP-06B – kubectl get all,hpa,configmap](screenshots/KEP-06B.png)

*6. kép: Telepítés: 8 erőforrás jött létre, minden Pod Running, a NodePort 80:31765, a HPA a kezdeti terhelés miatt már 4 replikára skálázott.*

### Alaptesztek

A frontend: `http://192.168.100.180:31765`

```bash
curl -s http://192.168.100.180:31765
curl -s http://192.168.100.180:31765/api/message
for i in $(seq 1 10); do curl -s http://192.168.100.180:31765/api/info; echo; done
time curl -s "http://192.168.100.180:31765/api/compute?seconds=10"
```

![KEP-07A – a frontend curl-lel](screenshots/KEP-07A.png)
![KEP-07B – a frontend böngészőben](screenshots/KEP-07B.png)

*7. kép: Az Nginx visszaadja a HTML oldalt.*

![KEP-08A – /api/message curl-lel](screenshots/KEP-08A.png)
![KEP-08B – /api/message a weboldalon](screenshots/KEP-08B.png)

*8. kép: A backend JSON válasza az Nginxen keresztül (HTTP 200).*

![KEP-09 – tíz /api/info hívás](screenshots/KEP-09.png)

*9. kép: Tíz /api/info hívás 5 különböző backend hostnévvel, alatta a backend Podok listája.*

![KEP-10 – /api/compute](screenshots/KEP-10.png)

*10. kép: A `seconds=10` számítás 10,51 s alatt 89 551 prímet talált, a `seconds=99` kérést a szerver 15 s-ra korlátozta.*

A Service DNS a klaszteren belül:

```bash
for i in 1 2 3 4 5 6; do kubectl exec -n th0eeq deploy/nginx-frontend -- wget -qO- http://python-backend:8765/api/info; echo; done
kubectl get endpointslices -n th0eeq -l kubernetes.io/service-name=python-backend
```

![KEP-11A – hívások az Nginx Podból](screenshots/KEP-11A.png)
![KEP-11B – EndpointSlice IP-címek](screenshots/KEP-11B.png)

*11. kép: A Service neve alapján érkező válaszok és az EndpointSlice 5 IP-címe, amelyek megegyeznek a backend Podok címével.*

```bash
kubectl top pods -n th0eeq
kubectl top nodes
```

![KEP-12 – kubectl top pods és top nodes](screenshots/KEP-12.png)

*12. kép: A CPU- és memóriametrikák minden Podra elérhetők.*

## 5. Terhelésgenerálás (Load generation)

A load generator a `load-generator-config` ConfigMapból kapja a beállításait:

| Paraméter | Jelentés | Alapérték |
|---|---|---|
| `BACKEND_URL` | a backend Service címe | `http://python-backend:8765` |
| `REQUEST_INTERVAL` | szünet két köteg között (s) | `1` |
| `COMPUTE_DURATION` | egy számítás hossza, a `seconds` paraméter (s) | `5` |
| `CONCURRENT_REQUESTS` | egyszerre küldött kérések száma kötegenként | `3` |

Működése: egy kötegben `CONCURRENT_REQUESTS` darab `/api/compute?seconds=COMPUTE_DURATION` kérést küld egyszerre, megvárja a válaszokat, kiírja a logba, melyik Pod válaszolt, majd `REQUEST_INTERVAL` másodpercet vár. Induláskor kiírja a beállításait.

![KEP-13 – a load generator logja](screenshots/KEP-13.png)

*13. kép: A load generator logja: az első sor a beállítások, utána a kötegek különböző backend Podokkal.*

A beállítások cseréje (a környezeti változók csak új Pod indulásakor töltődnek be, ezért kell a restart):

```bash
kubectl apply -f k8s/experiments/lg-high.yaml
kubectl rollout restart deployment/python-load-generator -n th0eeq
kubectl logs deploy/python-load-generator -n th0eeq | head -1
kubectl get hpa -n th0eeq
kubectl top pods -n th0eeq
```

A várható terhelés: egyszerre átlagosan `CONCURRENT × DURATION / (DURATION + INTERVAL)` számítás fut, és egy számítás legfeljebb 500m CPU-t használhat (a limit).

| Szint | INTERVAL / DURATION / CONCURRENT | Becsült backend CPU | Mért backend CPU (összesen) | HPA | Replikák |
|---|---|---|---|---|---|
| Alacsony | 15 / 1 / 1 | kb. 30m | kb. 58m | 29%/50% | 2 |
| Közepes | 10 / 2 / 2 | kb. 170m | kb. 153m | 38%/50% | 4 (rövid ideig 5) |
| Magas | 1 / 10 / 10 | max. 2500m | kb. 890m (139–214m / Pod) | 201%/50% | 5 |

A CPU-t szinte csak a backend Podok használták, az Nginx 1m-en, a load generator néhány millicore-on maradt.

![KEP-14A – alacsony terhelés beállítása](screenshots/KEP-14A.png)
![KEP-14B – alacsony terhelés: HPA és top pods](screenshots/KEP-14B.png)

*14. kép: Alacsony terhelés (15 / 1 / 1): rögtön a váltás után még 5 replika 12%-on, később 2 replika 29%-on.*

![KEP-15A – közepes terhelés beállítása](screenshots/KEP-15A.png)
![KEP-15B – közepes terhelés: HPA és top pods](screenshots/KEP-15B.png)

*15. kép: Közepes terhelés (10 / 2 / 2): 4 replika, 38%/50%.*

![KEP-16A – magas terhelés beállítása](screenshots/KEP-16A.png)
![KEP-16B – magas terhelés: HPA és top pods](screenshots/KEP-16B.png)

*16. kép: Magas terhelés (1 / 10 / 10): 5 replika, 201%/50%, a backend Podok 139–214m CPU-t használnak.*

## 6. Erőforrás-kezelés (Resource management)

| Komponens | CPU request | CPU limit | Memória request | Memória limit |
|---|---|---|---|---|
| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx frontend | 50m | 250m | 64Mi | 128Mi |
| Load generator | 50m | 200m | 64Mi | 128Mi |

- **Request:** a konténernek garantált mennyiség. A scheduler ez alapján választ node-ot, és a HPA is ehhez viszonyítja a kihasználtságot.
- **CPU limit:** a felső határ. Ha a konténer többet akarna, a kernel visszafogja (throttling), de nem állítja le.
- **Memórialimit:** ha a konténer túllépi, a kernel leállítja (OOMKilled), és a kubelet újraindítja.
- **Mérés:** nyugalmi állapotban a backend Podok néhány millicore-t, terhelés alatt Podonként 139–214m-et használtak, az Nginx 1m-et, a load generator 6m-et (KEP-12, KEP-16B). A legtöbb CPU-t a Python backend használja, mert ő számol.

## 7. HPA

A HPA YAML manifestben van megadva (`k8s/python-hpa.yaml`):

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: python-hpa
  namespace: th0eeq
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: python-backend
  minReplicas: 2
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
```

A HPA kb. 15 másodpercenként lekéri a Podok CPU-használatát, elosztja a requesttel (100m), átlagolja, és így számol:

```
kívánt replikák = ceil( jelenlegi replikák × átlagos kihasználtság / 50% )
```

Az eredményt 2 és 5 közé szorítja. Felfelé gyorsan skáláz, lefelé csak 5 perc várakozás (stabilization window) után. Példa: 2 replikánál 64% → ceil(2 × 64 / 50) = 3, és a HPA valóban 3-ra skálázott.

A HPA naplózása:

```bash
while true; do echo "$(date +%T) $(kubectl get hpa python-hpa -n th0eeq --no-headers)"; sleep 15; done | tee results/hpa-log.txt
kubectl describe hpa python-hpa -n th0eeq
```

**Felskálázás:** 15:24:13-kor 64% mellett 2 → 3 (15:24:29), 4 (15:24:59), 5 (15:26:17). Magas terhelésnél 175–247%/50% mellett is 5 maradt, mert a maxReplicas 5 (`ScalingLimited: TooManyReplicas`).

![KEP-17 – a HPA naplója felskálázáskor](screenshots/KEP-17.png)

*17. kép: A HPA naplója: 2 → 3 → 4 → 5 replika, magas terhelésnél 175–247% mellett is 5.*

![KEP-18 – kubectl describe hpa](screenshots/KEP-18.png)

*18. kép: `kubectl describe hpa` magas terhelés alatt: 184%/50%, 5 current / 5 desired, ScalingLimited: TooManyReplicas.*

**Leskálázás:** a terhelést a `kubectl scale deployment python-load-generator --replicas=0 -n th0eeq` paranccsal állítottam le. A CPU 1%-ra esett (15:37:27), de a HPA még kb. 5 percig 5 replikát tartott, és 15:42:19-kor állt vissza 2-re („New size: 2; reason: All metrics below target”).

![KEP-19A – a HPA naplója leskálázáskor](screenshots/KEP-19A.png)
![KEP-19B – a leskálázás eseménye](screenshots/KEP-19B.png)

*19. kép: Leskálázás: 1%-on még 5 percig 5 replika, utána 2.*

## 8. Hibatűrés (Fault tolerance)

### Python backend Pod törlése

```bash
kubectl get pods -n th0eeq -l app=python-backend -w        # 1. terminál
kubectl delete pod python-backend-866dc49dc7-xxgc8 -n th0eeq  # 2. terminál
```

A ReplicaSet azonnal új Podot indított (`python-backend-866dc49dc7-s5bkr`), ami kb. 8 s alatt lett ready. A közben fél másodpercenként futó `/api/info` hívások végig HTTP 200-at kaptak. A HPA replikaszáma előtte és utána is 5 volt.

![KEP-20A – a backend Pod törlése](screenshots/KEP-20A.png)
![KEP-20B – a Podok a törlés után](screenshots/KEP-20B.png)
![KEP-20C – ReplicaSet és HPA a törlés után](screenshots/KEP-20C.png)

*20. kép: Backend Pod törlése: új Pod kb. 8 s alatt, a hívások végig 200-at kapnak, a HPA 5 replikát mutat.*

### Nginx Pod törlése

```bash
kubectl delete pod -n th0eeq -l app=nginx-frontend
```

Az új Pod kb. 2 s alatt lett ready. Mivel az Nginxből csak 1 replika van, kb. 3 másodpercig (16:09:11–16:09:14) nem jött válasz, utána újra 200.

![KEP-21 – az Nginx Pod törlése](screenshots/KEP-21.png)

*21. kép: Nginx Pod törlése: új Pod kb. 2 s alatt, rövid kiesés.*

A Deployment, a ReplicaSet és a Service szerepére vonatkozó kérdések válaszai a [README.txt](README.txt) fájlban vannak.

### Frissítések újralétrehozás nélkül

**Nginx HTML (8.1):** az `index.html` módosítása után újrageneráltam és alkalmaztam a ConfigMapot, majd újraindítottam az Nginxet.

```bash
kubectl apply -f k8s/nginx-configmap.yaml
kubectl rollout restart deployment/nginx-frontend -n th0eeq
```

![KEP-22A – a ConfigMap frissítése](screenshots/KEP-22A.png)
![KEP-22B – az új oldal a böngészőben](screenshots/KEP-22B.png)

*22. kép: A frissített oldal: „Kubernetes homework - updated page (v2)”.*

**Python 2.0 (8.2):** a `/api/message` szövege „Hello from Python! (version 2.0)” lett.

```bash
docker build -t docker.io/szamimate/python-homework:2.0 python-app
docker push docker.io/szamimate/python-homework:2.0
kubectl set image deployment/python-backend python-backend=docker.io/szamimate/python-homework:2.0 -n th0eeq
kubectl rollout status deployment/python-backend -n th0eeq
kubectl set image deployment/python-load-generator load-generator=docker.io/szamimate/python-homework:2.0 -n th0eeq
```

A Kubernetes rolling update-tel, egyesével cserélte az 5 Podot (új ReplicaSet: `python-backend-6fc4485cdd`). A folyamatos hívásokban a verzió hiba nélkül váltott 1.0-ról 2.0-ra.

![KEP-23A – a 2.0-s image feltöltése](screenshots/KEP-23A.png)
![KEP-23B – rolling update](screenshots/KEP-23B.png)

*23. kép: Rolling update: rollout status, rollout history, a két ReplicaSet és a verzióváltás.*

**Load generator konfiguráció (8.3):** lásd az [5. fejezetet](#5-terhelésgenerálás-load-generation) (KEP-14 – KEP-16).

## 9. Helm

A chart neve `TH0EEQHW`, a mappája `helm/webapp`, a release neve `webapp`. Minden beállítás a `values.yaml`-ban van, a sablonokban nincs beégetett érték. A chart részletes leírása: [helm/webapp/README.md](helm/webapp/README.md).

A Helm előtt törölni kell a kézzel létrehozott erőforrásokat, mert a Helm nem veszi át őket:

```bash
kubectl delete -f k8s/ -n th0eeq
```

### Ellenőrzés és renderelés

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace th0eeq
```

![KEP-24A – helm lint](screenshots/KEP-24A.png)
![KEP-24B – helm template](screenshots/KEP-24B.png)

*24. kép: A `helm lint` nem talált hibát, a `helm template` mind a 8 erőforrást legenerálta.*

### Telepítés

```bash
./deploy.sh
```

A `deploy.sh` ellenőrzi, hogy van-e Helm, a `helm status` alapján eldönti, hogy install vagy upgrade kell, a `th0eeq` namespace-be telepít, és a végén kiírja a release állapotát. A `--create-namespace` kapcsolót csak akkor adja hozzá, ha van jog namespace-t létrehozni. (A feladat 9.4-es példája a `webapp` namespace-t használja, de a 10.3-as feltétel szerint minden erőforrásnak a Neptun-kódos namespace-ben kell lennie, ezért itt `th0eeq` szerepel.)

![KEP-25A – az első ./deploy.sh futás](screenshots/KEP-25A.png)
![KEP-25B – a futó Podok](screenshots/KEP-25B.png)

*25. kép: Az első `./deploy.sh` futás: helm install, REVISION 1, minden Pod elindult.*

### A release vizsgálata

```bash
helm list -n th0eeq
helm status webapp -n th0eeq
helm get values webapp -n th0eeq
helm get values webapp -n th0eeq --all
```

![KEP-26A – helm list és helm status](screenshots/KEP-26A.png)
![KEP-26B – helm get values](screenshots/KEP-26B.png)

*26. kép: A webapp release deployed állapotban, TH0EEQHW-0.1.0 charttal. A `helm get values` null, mert nem adtam meg `--set`-et.*

### Upgrade

```bash
sed -i 's/requestInterval: 1/requestInterval: 3/' helm/webapp/values.yaml
./deploy.sh
helm history webapp -n th0eeq
kubectl logs deploy/python-load-generator -n th0eeq | head -1
```

A szkript az upgrade ágat választotta, REVISION 2 lett. A `checksum/config` annotáció miatt a load generator magától újraindult, és a logja már `REQUEST_INTERVAL=3.0`-t mutatott.

![KEP-27A – a values.yaml módosítása és az upgrade](screenshots/KEP-27A.png)
![KEP-27B – helm history és az új beállítás](screenshots/KEP-27B.png)

*27. kép: Upgrade: REVISION 2, és az új beállítás eljutott a futó alkalmazásig.*

### Eltávolítás és újratelepítés

```bash
helm uninstall webapp -n th0eeq
helm list -n th0eeq
kubectl get all,hpa,configmap,secret -n th0eeq
./deploy.sh
```

A `helm uninstall` törli a release mind a 8 erőforrását (3 Deployment a ReplicaSetekkel és Podokkal, 2 Service, a HPA, 2 ConfigMap) és a release-előzményeket tároló Secreteket. A namespace megmarad, mert a Helm nem tekinti a release részének, benne csak a `kube-root-ca.crt` ConfigMap marad. Ezután a `./deploy.sh` újra telepíti az alkalmazást.

![KEP-28 – helm uninstall](screenshots/KEP-28.png)

*28. kép: `helm uninstall` után üres a `helm list`, a namespace-ben csak a kube-root-ca.crt maradt.*

![KEP-29A – újratelepítés ./deploy.sh-val](screenshots/KEP-29A.png)
![KEP-29B – a futó Podok](screenshots/KEP-29B.png)

*29. kép: Újratelepítés ugyanazzal a szkripttel: REVISION 1, minden Pod Running.*

## 10. Teszteredmények (Test results)

| Sz. | Teszt | Elvárt eredmény | Bizonyíték | Eredmény |
|---|---|---|---|---|
| 1 | Frontend elérése | Az Nginx visszaadja a HTML oldalt | KEP-07 | ✅ Megfelelt |
| 2 | `/api/message` hívása | A Python JSON-t ad vissza | KEP-08 | ✅ Megfelelt |
| 3 | `/api/info` többszöri hívása | Különböző backend hostnevek | KEP-09, KEP-11 | ✅ Megfelelt |
| 4 | `/api/compute` hívása | Lefut a CPU-igényes számítás | KEP-10 | ✅ Megfelelt |
| 5 | Backend replikák | Legalább két Python Pod fut | KEP-06, KEP-09 | ✅ Megfelelt |
| 6 | Erőforrás-fogyasztás | Elérhetők a CPU- és memóriametrikák | KEP-12 | ✅ Megfelelt |
| 7 | Terhelés növelése | Nő a Python CPU-használata | KEP-15, KEP-16 | ✅ Megfelelt |
| 8 | HPA megfigyelése | Nő a replikák száma, legfeljebb 5-ig | KEP-17, KEP-18 | ✅ Megfelelt |
| 9 | Terhelés csökkentése | A replikák száma visszaáll 2-re | KEP-19 | ✅ Megfelelt |
| 10 | Python Pod törlése | A Kubernetes új Podot indít | KEP-20 | ✅ Megfelelt |
| 11 | Nginx Pod törlése | A Kubernetes új Podot indít | KEP-21 | ✅ Megfelelt |
| 12 | ConfigMap módosítása | Érvényes lesz az új konfiguráció | KEP-22, KEP-14 | ✅ Megfelelt |
| 13 | Python image frissítése | Rolling update történik | KEP-23 | ✅ Megfelelt |
| 14 | Telepítés Helmmel | Minden erőforrás települ | KEP-24, KEP-25, KEP-26 | ✅ Megfelelt |
| 15 | Upgrade Helmmel | Érvényesül a konfigurációváltozás | KEP-27 | ✅ Megfelelt |
| 16 | Eltávolítás Helmmel | Eltűnik a Helm release | KEP-28, KEP-29 | ✅ Megfelelt |

A kötelezően bemutatandó eredmények:

| Követelmény | Kép |
|---|---|
| Működő Nginx frontend | KEP-07 |
| Sikeres kommunikáció a Python backenddel | KEP-08 |
| Legalább két különböző backend hostnév | KEP-09, KEP-11 |
| CPU-fogyasztás terhelés alatt | KEP-15, KEP-16 |
| HPA felskálázás 2-ről több replikára | KEP-17, KEP-18 |
| HPA visszaskálázás 2 replikára | KEP-19 |
| Sikeres Helm telepítés és upgrade | KEP-25, KEP-27 |

A mentett terminálkimenetek a `results/` mappában vannak (pl. `results/hpa-log.txt`).
