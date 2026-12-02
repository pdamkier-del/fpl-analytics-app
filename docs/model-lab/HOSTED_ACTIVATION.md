# Aktivér Model Lab på den eksisterende hosting

Model Lab bruger den eksisterende gratis Render-service og dens Neon-forbindelse. Render håndterer godkendelse, kø og lagring. GitHub Actions udfører beregningerne med de verificerede offentlige referenceinput. De to forskere bruger hver sin browsernøgle. Samme person bruger sin egen nøgle på både computer og telefon.

## Ejerens engangsopsætning

GitHub-forbindelsen til Codex svarer med HTTP 403 på repositoryets Actions-secrets og -variable. Opret indstillingerne i de to administrationskonsoller. Gem værdierne dér og hold dem ude af issue, chat, shellhistorik og offentlige logs.

1. Åbn [oprettelse af GitHub-token](https://github.com/settings/personal-access-tokens/new). Vælg et fine-grained token med ejer `pdamkier-del`, adgang til kun `fpl-analytics-app` og repository-tilladelsen **Actions: Read and write**. Vælg en udløbsdato. Tokenet bruges i Render til at starte den eksisterende worker.
2. Opret de følgende værdier i et privat miljø med Python 3 og OpenSSL. Brug en separat mappe uden for ethvert Git-checkout. Kommandoen viser ingen nøgleværdier. Brug en password manager til overførslen fra filerne til de to administrationskonsoller og til at dele hver forskers egen nøgle.

   ```sh
   umask 077
   mkdir -m 700 fpl-hosted-bindings
   cd fpl-hosted-bindings
   python3 - <<'PY'
   import base64
   import hashlib
   import json
   from pathlib import Path
   import secrets
   import subprocess

   Path('worker-token.txt').write_text(secrets.token_urlsafe(32))
   subprocess.run(['openssl', 'genpkey', '-algorithm', 'Ed25519',
                   '-out', 'signing-key.pem'], check=True)
   public = subprocess.check_output(['openssl', 'pkey', '-in', 'signing-key.pem',
                                     '-pubout', '-outform', 'DER'])
   Path('public-key.txt').write_text(base64.b64encode(public).decode('ascii'))
   owners = {}
   for researcher in ('researcher-1', 'researcher-2'):
       key = secrets.token_urlsafe(32)
       Path(f'{researcher}.txt').write_text(key)
       owners[hashlib.sha256(key.encode()).hexdigest()] = secrets.token_hex(32)
   Path('owners.json').write_text(json.dumps(owners, separators=(',', ':')))
   PY
   ```

3. I [GitHub Actions-secrets](https://github.com/pdamkier-del/fpl-analytics-app/settings/secrets/actions) oprettes disse to **repository secrets**.

   | Navn | Værdi |
   | --- | --- |
   | `MODEL_LAB_WORKER_TOKEN` | Indholdet af `worker-token.txt` |
   | `MODEL_LAB_SIGNING_KEY` | Hele `signing-key.pem`, inklusive PEM-linjerne |

   Opret følgende **repository variable** under [GitHub Actions-variables](https://github.com/pdamkier-del/fpl-analytics-app/settings/variables/actions).

   | Navn | Værdi |
   | --- | --- |
   | `MODEL_LAB_HOSTED_API` | `https://fpl-analytics-private-manager.onrender.com` |

4. Åbn [Environment for `fpl-analytics-private-manager`](https://dashboard.render.com/web/srv-db5lc0g473hc73bitom0/env). Behold den eksisterende `DATABASE_URL` og alle eksisterende indstillinger. Tilføj værdierne nedenfor, og vælg **Save only**. Den præcise revision deployes særskilt efter de øvrige checks.

   | Navn | Værdi |
   | --- | --- |
   | `MODEL_LAB_ENABLED` | `1` |
   | `MODEL_LAB_MIGRATE` | `1` ved første deploy |
   | `MODEL_LAB_ACTIONS_TOKEN` | GitHub-tokenet fra trin 1 |
   | `MODEL_LAB_WORKER_TOKEN` | Samme `worker-token.txt` som i Actions |
   | `MODEL_LAB_PUBLIC_KEY` | Indholdet af `public-key.txt` |
   | `MODEL_LAB_OWNERS` | Hele `owners.json` |
   | `MODEL_LAB_WORKER_REF` | `model-lab-hosted-candidate-20261201` |
   | `MODEL_LAB_RUNTIME_REVISION` | `02882287f03541cf2a0eb73e5bff6da09201b12d` |

Når indstillingerne er gemt, meld kun at de er sat. Del `researcher-1.txt` og `researcher-2.txt` privat med den respektive forsker. Ved senere nøglerotation kan den samme ejeridentitet bevares ved at udskifte den tilsvarende nøgles SHA-256 i `MODEL_LAB_OWNERS`.

## Gates før offentlig aktivering

1. Klargør den præcise [gatewayrevision `fe3d7f9`](https://github.com/pdamkier-del/fpl-analytics-app/commit/fe3d7f9f296806bba9af40143fb5ed819fa820d4) på den eksisterende deploybranch. Kontrollér for mellemliggende brancheændringer. Deploy manuelt på den eksisterende service og aflæs den faktiske commit og runtime. Den almindelige managerservice skal fortsat returnere samme `adapter_sha256`, `preview_worker_sha256` og `history_worker_sha256`.
2. Verificér ejerbegrænset `GET /model-lab-runner/v1/info`. Den udfører et opslag i Neon under ejerens Model Lab-scope. Hvis migrationen afvises, kontrollér migrationsrollen i det eksisterende [Neon-projekt](https://console.neon.tech/) og anvend den versionsstyrede migration med projektets autoriserede rolle. Del ingen forbindelsesstreng. Bekræft at managerens arkiv fungerer. Gem derefter `MODEL_LAB_MIGRATE=0` til næste restart.
3. Indsend en ny, understøttet beregning på det frosne referencegrundlag. Følg dispatch, kø, leasing og signaturen på resultatet. Gem en modelversion og en forskningskonklusion. Genstart Render, og verificér de samme identiteter og checksums i både en frisk desktop- og mobilbrowser. Kontrollér at den anden forsker får 404 ved direkte opslag af de første records og ingen af dem i sine lister. Undersøg faktisk svartid ved koldstart.
4. Byg Pages-aktiverne med `LAB_HOSTED_API=https://fpl-analytics-private-manager.onrender.com`. Brug det eksisterende `publish-parameter-explorer.yml`-overlay på den validerede produktionspakke og sammenlign de seks produktionschecksums. Gentag browserforløbene på den [offentlige Model Lab-adresse](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/). Kontrollér MM, PM, TS, MM+PM, TS-formler, TS-batch og forskningslog. Historisk online genberegning bruger en særskilt inputkontrakt og er endnu lokal. Offentligt tilgængelige historiske scores og filtre fungerer uden forskeradgang.

Rollback bruger Render-deploy `dep-dc5kt1ec6qcc739euu0g` på commit `5984798ac567340f9693c489c24b08f7f0e7d26a` og det eksisterende Pages-overlay med kilde `4f8d405251b77b77ee0dc632787dd170eb454379` og aktiver fra `cf92bdcf9c81097e93571b90420a3dc4e60ed801`. Behold databasehistorikken. Disse er rollbackmål registreret før denne aktivering.

## Særskilt blokering for ordinær B-publicering

Den faktiske GW14-kørsel har HTTP 401 ved FotMob-kildens inventar for `prem`, `cl`, `el`, `conf`, `conf_qual`, `fa` og `efl`. Der skal genetableres autoriseret adgang for den eksisterende indsamler eller valideres en kilde med tilsvarende dækning og samtidighed. Genkør derefter eksisterende B-inputkæde med en ny gyldig deadline. Den arkiverede kampkontekst i PR #88 bruges til visning med oprindelig observationsdato. [Kildekvittering fra Actions](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46754581035) · [PR #88](https://github.com/pdamkier-del/fpl-analytics-app/pull/88)
