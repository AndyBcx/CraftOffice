# Napi ArtCraft-frissítési kör (CraftOffice)

A frissítések a CraftOffice programjaiba kerülnek, az ArtCraft programjaihoz nem nyúlunk.
A Vormantist nem fejlesztjük. Fordítást (buildet) csak a GitHub végez.

## Előkészítés (új munkamenetben)

```sh
git clone -q https://github.com/AndyBcx/CraftOffice /tmp/co-push
mkdir -p /tmp/tr /tmp/rt2 && cp /tmp/co-push/extra/kor/* /tmp/tr/ && chmod +x /tmp/tr/*.sh
tar xzf /tmp/co-push/bundle/patches.tar.gz -C /tmp/tr      # -> /tmp/tr/patches
```

## A kör

1. **Lista:** minden `app: X, src: rebase:OLD:PIN` sorhoz (`.github/workflows/build.yml`) az upstream
   `git ls-remote https://github.com/storytold/X HEAD`; ahol eltér a PIN-től, a `/tmp/applist`-be
   kerül `X OLD ÚJFEJ` sor (OLD marad az első hash, a patchek alapja).
2. **Rebase:** `bash /tmp/tr/check2.sh X` minden appra -> `/tmp/rt2/c-X/appsrc`. „X OK” = illeszkedik.
3. **Nem illeszkedő -1 patch:** `git apply --reject` a c- fán, a `.rej` darabokat kézzel az új kódba
   írni (a CraftOffice-funkció maradjon meg), majd a fát `/tmp/rt2/g-X/appsrc`-be másolni, és
   `bash /tmp/tr/regen2.sh X <a -1 patch fájljai + a módosított fájlok>` -> `/tmp/tr/new-X-1.patch`,
   ezt `extra/X-1.patch`-ként commitolni. A -N≥2 patcheket a rebase_app.py maga viszi át.
4. **Fordítások:** `bash /tmp/tr/gapnew.sh X` (az előző pin óta új német kulcsok, amelyek a magyar /
   román katalógusból hiányoznak). Magyar: tegező; román: magázó (dvs.), ș/ț vesszővel.
   A craft-i18n (`I18N_REF`): `extra/craft-i18n.patch` illeszkedjen az új fejre (`git apply --check`).
5. **Commit:** a pinek (`rebase:OLD:ÚJFEJ`) és az I18N_REF frissítése a build.yml-ben (I18N_REF a
   build-linux.yml-ben és a build-web.yml-ben is), magyar üzenet, végén `[skip ci]`, szerző
   `AndyBcx <andybcx@users.noreply.github.com>`, push a `main`-re.
6. **Buildek:** appokként `gh api -X POST repos/AndyBcx/CraftOffice/actions/workflows/<wf>/dispatches
   -f ref=main -f "inputs[only]=X"` a build.yml, build-linux.yml, build-web.yml workflow-ra
   (az anicraftnak nincs web/Android-változata). Android: amikor a web-build kész,
   `bash /tmp/tr/andr.sh <a dispatch UTC ideje, pl. 2026-12-18T19:00>` (ismételhető).
   Hibás build: a napló alapján javítani (gyakran upstream-hiba: az app nincs hozzáigazítva a
   craft-libs új API-jához), új -1 patch, push, újraindítás.
7. **Darkroom-tároló** (`AndyBcx/craftoffice-darkroom`), ha a lightcraft frissült: az
   `artcraft-upstream` ágra az új upstream fa (`git archive ÚJFEJ`), majd `main`: `merge -s ours`, a fa
   cseréje a rebase-elt + -1 fára az `extra/egui_hooks.py` után, a CRAFTOFFICE.md megtartásával.
