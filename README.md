# Okos otthon monitorozó rendszer

A projekt egy gyszerűsített okos otthon monitorozó és vezérlő rendszer, amit három, egymással együttműködő Docker Swarm service valósít meg.

## Az alkalmazás célja

A rendszer egy háztartás néhány jellemző IoT szenzorát és egy aktuátorát szimulálja. Van ajtószenzor (nyitva/zárva), hőmérsékletszenzor és kameraállapot szenzor, valamint egy ajtózár aktuátor, amit vezérelni lehet. A felhasználó a böngészőből manuálisan is tud szenzoreseményeket generálni és a zárat nyitni-zárni, de be lehet kapcsolni egy automatikus szimulációt is, ami 5 másodpercenként véletlenszerű adatokat küld a rendszernek. Minden rögzített adat tartósan tárolódik, az oldal pedig 3 másodpercenként magától frissíti az aktuális állapotot és az eseménytörténetet. Ezzel teljesül a kiírás azon elvárása, hogy az alkalmazás valós felhasználói műveletet valósítson meg: adatok létrehozását és visszaolvasását.

## Architektúra

```mermaid
flowchart LR
    U["Felhasználó böngészője"] -->|HTTPS| CF["Cloudflare Quick Tunnel"]
    CF -->|HTTP 8080| FE

    subgraph Swarm["Docker Swarm - iot stack, webnet overlay hálózat"]
        FE["frontend: Nginx reverse proxy + dashboard (2-3 replika)"]
        BE["backend: Flask REST API (2 replika, healthcheck)"]
        DB["redis server: Redis 7, named volume, Docker secret"]

        FE -->|"/api proxy"| BE
        BE -->|"redis-server:6379"| DB
    end
```

A frontend egy Nginx alapú service, ami kiszolgálja a statikus dashboardot, és egyúttal reverse proxyként is működik: minden /api/ kezdetű kérést a backend felé továbbít, a service nevét használva célcímként. Ez az egyetlen pont, aminek a portja (8080) ténylegesen
publikálva van kifelé. A backend egy Flask alapú API, ami a szenzor és aktuátor végpontokat szolgálja ki, és minden állapotváltozást a Redis-ben tárol el. A Redis maga egy replikában fut, AOF-naplózással és egy named volume-mal, hogy a konténer újraindítása vagy akár teljes
újralétrehozása se okozzon adatvesztést, a hozzáférését pedig egy Docker secret-ben tárolt jelszó védi.

## Előfeltételek

A telepítéshez szükség van Docker Desktopra (Windows alatt WSL2 háttérrel, Swarm mód támogatással), egy Docker Hub fiókra, ahova a saját image-ek feltölthetők, valamint a cloudflared parancssori eszközre a nyilvános eléréshez. Utóbbi Windows-on egyszerűen
telepíthető a `winget install --id Cloudflare.cloudflared` paranccsal.

## Build és deploy lépések

Előbb mindkét saját image-et meg kell építeni:

```powershell
cd backend
docker build -t iot-backend:1.0 .
cd ../frontend
docker build -t iot-frontend:1.0 .
```

Utána be kell jelentkezni a Docker Hub-ra, át kell címkézni az image-eket a saját felhasználónévre, és fel kell tölteni őket, mert a `docker stack deploy` önmagában nem épít image-et, csak a már létező, registryben elérhető image-eket használja:

```powershell
docker login
docker tag iot-backend:1.0 felhasznalonev/iot-backend:1.0
docker tag iot-frontend:1.0 felhasznalonev/iot-frontend:1.0
docker push felhasznalonev/iot-backend:1.0
docker push felhasznalonev/iot-frontend:1.0
```

Ha ez megvan, jöhet a Swarm inicializálása és a stack telepítése:

```powershell
docker swarm init
docker stack deploy -c stack.yml iot
docker stack services iot
docker stack ps iot
```

## Tesztelés

A kiírás négy kötelező tesztet ír elő. A funkcionális teszt során szenzor és aktuátor adatokat rögzítettem és azt olvastam vissza a publikált porton keresztül, sikerrel. A skálázási tesztben a frontend service replikaszámát 3-ra növeltem, a Swarm ezt visszaigazolta. A hibatűrési teszthez szándékosan leállítottam egy futó backend-konténert és a Swarm néhány másodpercen belül magától elindított egy pótlást. A perzisztenciateszt során a Redis-konténert teljesen megsemmisítettem, majd újralétrehoztam és a korábban rögzített adatok, pontosan ugyanazzal az időbélyeggel, megmaradtak a named volume-nak köszönhetően. Végül a nyilvános URL-t egy, a telepítő géptől teljesen független hálózatról is leteszteltem és onnan is elérhető volt.

## Nyilvános URL

Fontos tudni, hogy a nyilvános URL egy ideiglenes cím, ami csak addig működik,
amíg a cloudflared folyamat fut a bemutatást végző gépen. Elindítása:

```powershell
cloudflared tunnel --url http://localhost:8080
```

## Biztonság

A Redis jelszava nem kerül bele a kódba vagy a verziókezelésbe, hanem
egy Docker secret-en keresztül jut el a szolgáltatásokhoz, a helyi
`secrets/redis_password.txt` fájlt pedig a `.gitignore` zárja ki a
commitokból. Kifelé kizárólag a frontend portja van nyitva, a backend
és az adatbázis csak a belső hálózaton, egymás között érhető el. Az
összes image-verzió rögzített, sehol nem szerepel `latest` tag.

## Ismert korlátozások

A projekt egyetlen Swarm node-on fut, ami manager szerepben van, ezért
a hibatűrési teszt csak task-szintű helyreállást bizonyít, node-
szintűt nem. A TryCloudflare URL ideiglenes és minden egyes indításkor
megváltozik, ezért hosszútávú vagy éles használatra nem alkalmas. A
Redis jelszava egy egyszerű, fejlesztési célra szánt placeholder,
éles környezetben ezt természetesen cserélni kellene.

## Mappastruktúra

A `backend` mappa tartalmazza a Flask API-t és a hozzá tartozó
Dockerfile-t, a `frontend` az Nginx konfigurációt, a statikus
dashboardot és annak Dockerfile-ját. A `secrets` mappában van a Redis
jelszava (ez gitignore-olva van), a `docs` mappa alatt található a
teljes végrehajtási napló, a PDF-dokumentáció forrása és a
képernyőképek. A repository gyökerében van a `stack.yml`, ami a
három service-t, az overlay hálózatot, a named volume-ot és a
secretet írja le.
