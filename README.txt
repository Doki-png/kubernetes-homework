Kubernetes házi feladat – TH0EEQ
7.3 Válaszok a hibatűrési kérdésekre
=====================================

1. Mi a Deployment szerepe?

A Deployment deklaratívan leírja egy állapot nélküli alkalmazás kívánt állapotát:
milyen Pod-sablonból (image, környezeti változók, erőforrások, probe-ok) hány
példány fusson, és hogyan történjen a frissítés. A Podokat nem közvetlenül kezeli,
hanem ReplicaSeteken keresztül. Ha a Pod-sablon megváltozik (pl. új image-tag),
új ReplicaSetet hoz létre, és fokozatosan átviszi rá a Podokat (rolling update).
A régi ReplicaSetet 0 replikával megtartja, így vissza lehet lépni
(kubectl rollout undo).

Példa a házi feladatból: a python-backend Deployment 1.0-ról 2.0-ra frissítésekor
létrejött a python-backend-6fc4485cdd ReplicaSet 5 Poddal, a régi
python-backend-866dc49dc7 pedig 0 Poddal megmaradt.


2. Mi a ReplicaSet szerepe?

A ReplicaSet biztosítja, hogy a címkeszelektorának megfelelő Podokból mindig
pontosan a kívánt számú fusson. Ha kevesebb van (pl. valaki töröl egy Podot, vagy
leáll egy node), a sablonból újat hoz létre. Ha több van, töröl. A Deployment
minden verziójához saját ReplicaSet tartozik, ezeket a pod-template-hash címke
különbözteti meg.


3. Mi a Service szerepe?

A Service állandó nevet (DNS-név, pl. python-backend), virtuális IP-címet és
portot ad a folyamatosan változó Podok elé. A címkeszelektora alapján nyilvántartja
a ready Podok címét (EndpointSlice), és elosztja köztük a forgalmat. A ClusterIP
típus csak a klaszteren belül érhető el (a backend: 8765 -> 5000), a NodePort
típus minden node egy fix portján kívülről is (a frontend: 31765).


4. Miért nem romlik el véglegesen az alkalmazás egy Pod törlésétől?

Mert a kívánt állapot (replikaszám és sablon) a Deploymentben és a ReplicaSetben
van, nem a Podban. A Pod törlése után a ReplicaSet észleli, hogy kevesebb Pod fut
a kívántnál, és azonnal újat indít. A Service közben csak a ready Podoknak küld
forgalmat, így a többi replika kiszolgál, az új Pod pedig a readiness probe
sikere után automatikusan bekerül a végpontok közé. A kliensek a Service nevét
használják, nem a Pod IP-jét, ezért az új Pod másik IP-címe sem okoz gondot.

Mérés: a python-backend-866dc49dc7-xxgc8 törlése után a ReplicaSet azonnal
létrehozta a python-backend-866dc49dc7-s5bkr Podot, ami kb. 8 s alatt lett ready.
A közben fél másodpercenként futó /api/info hívások végig HTTP 200-at kaptak.
Az Nginx Pod törlésekor az új Pod kb. 2 s alatt lett ready, de mivel az Nginxből
csak 1 replika fut, kb. 3 másodpercig nem jött válasz. Két replikával ez a kiesés
sem lett volna.


5. Mi történik a HPA replikaszámával, ha törlünk egy Python Podot?

Nem változik. A HPA a Deployment replicas mezőjét állítja, a Pod törlése ezt nem
érinti, a ReplicaSet ugyanarra a számra pótolja a Podot. Rövid ideig eggyel
kevesebb ready Pod fut, ez legfeljebb egy-egy HPA-mérést befolyásolhat, de a
törlés önmagában nem okoz skálázást. A mérésemben a kubectl get hpa REPLICAS
értéke a törlés előtt és után is 5 volt.
