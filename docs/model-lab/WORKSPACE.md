# Interactive Model Workspace

Model Workspace bruger den uforanderlige GW13–18-reference fra PR #82 og den eksisterende fase 1C-runtime. En arbejdsversion binder en enkelt ændring til reference, kamp og operatorversion. Beregningssporet viser det fulde run-ID, numeriske artefakter, modelcommits, scenarieprofil og starttilstand. Forhåndsvisning, simulerede konsekvenser og målinger på officielle udfald har hvert sit afsnit i brugerfladen. [Model Workspace](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/workspace/) · [Fase 1C](../../model_lab/PHASE_1C_AUDIT.json)

## Direkte på hjemmesiden

- Vælg en af de tre faktiske, publicerede kørsler i **Godkendt ændring**. MM ændrer McGinns betingede startvarighed til 44 fysiske minutter. PM lægger ét hypotetisk point til pr. træk med spilletid i samme kamp. TS vælger ρ = 0,90 i objektiv og beam-rangering med ρ = 0,60 i kandidatgenereringen.
- Skift spiller eller prognoseværdi for at se reference og arbejdsversion på samme GW-akse, samt værdier og differencer. Kampen viser de empiriske minut- og pointfordelinger på fælles akser og tabellen over alle berørte spillere. De to fordelinger kan sammenlignes pr. bin. Det koblede RNG-forbrug kan ændre rækkefølgen af hændelser, så MM-visningen bruger marginaler frem for parrede draw-differencer.
- Sammenlign den chipfri seks-GW-plan på fælles syntetisk starttilstand. Se køb, salg, brutto-xP, hitpoint, bank, gratis transfers og første uges opstilling med kaptajn. Diagrammet viser xP efter hits. Planværdierne vises med deres respektive vægte.
- Undersøg ρᵏ for tal mellem 0 og 1 under **Matematisk forhåndsvisning**. Denne funktion evaluerer selve vægten. De eksekverbare TS-konfigurationer er fortsat 0,60 og 0,90.
- Brug **Historisk evaluering** til Brier score, log-loss og kalibrering for start, nul minutter, mindst 60 minutter og præcis 90 minutter. Minutter og point understøtter MAE, RMSE og bias. Vælg alle spillere, en enkelt spiller, klub ved prognosen, position, arkiveret rolle eller en GW-periode. Filtrene kombineres. Kampværdierne for et hold måler klubbens spillere. [Historisk evaluering](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/evaluation/)
- Browseren kan hente en anmodning til en lokal kørsel og åbne den signerede fil med den uafhængigt valgte offentlige Ed25519-nøgle. Det offentlige link gemmer draftkonfigurationen. Importerede data er i hukommelsen i den åbne fane og skal vælges igen efter genindlæsning. De publicerede kørsler kan altid genåbnes fra deres offentlige links.

## Lokal eksekvering

Nye varigheder, spillere og kampe kræver den isolerede lokale Python-runtime. Pages kan vise det signerede resultat med samme grafer, tabeller og spor som de publicerede eksempler. Det godkendte scope er én kamp, én berørt markspiller i MM, bonus 0 eller 1 i PM og den samme chipfri, syntetiske seks-GW-plan. Opsæt den frosne MM/PM-revision `161b67b6`, managerrevisionen `5984798a`, permanent input-ZIP, original forecast-Release, ledsagerfiler og restaureret SQLite som beskrevet i runbooken. [Referenceopsætning](../../model_lab/README.md) · [De fem runtime-stier](../../model_lab/PHASE_1_AUDIT.md#reproducer-fase-1c)

Vælg en ændring i Workspace og tryk **Hent beregningsanmodning** under **Lokal beregning og signeret import**. Gem den som `model-lab-request.json` i `$LAB_TMP`. Kør fra kilden til denne version af Workspace. Brug egen signeringsnøgle. Hold den private fil lokalt og vælg kun den offentlige fil i browseren.

```sh
umask 077
openssl genpkey -algorithm ED25519 -out "$LAB_TMP/workspace-private.pem"
openssl pkey -in "$LAB_TMP/workspace-private.pem" -pubout -out "$LAB_TMP/workspace-public.pem"
python -m model_lab.engine.workspace --paths "$LAB_TMP/paths.json" run \
  --request "$LAB_TMP/model-lab-request.json" --signing-key "$LAB_TMP/workspace-private.pem" \
  --out "$LAB_TMP/workspace-signed.json"
```

Vælg først `workspace-public.pem`, dernæst `workspace-signed.json` i samme konfiguration i Workspace. Browseren verificerer signaturen og binder kvitteringen til valgte anmodning, frossen runtime, syntetisk starttilstand, kamp og horisont. GitHub Pages modtager kun læseforespørgsler. Installerede pakker og rene numeriske kilde-worktrees skal svare til referencens runbook. En konfiguration uden en matchende beregning viser referencekurven og sin status.

## Målt arbejdsgang og mekanismer

| Faktisk kørsel på Aston Villa–Fulham, GW13 | Fysisk xM for McGinn | xP for McGinn | Konsekvens |
| --- | ---: | ---: | --- |
| Frosset reference | 68,0747 | 4,6500 | Oprindelige 400 træk |
| MM · 44 minutters betinget startvarighed | 66,9607 | 4,0175 | Ændrede scenarier eller momenter for 49 af 62 spillere |
| MM · browseranmodning med 45 minutter, lokal beregning, signeret import | 67,0244 | 4,0050 | 49 berørte spillere. Den syntetiske seks-GW-sti og ugevis forventet holdscore var identiske med referencekørslen |
| PM · +1 ved spilletid, præcis pr. draw | 68,0747 | 5,6425 | Minutvektorer, hændelser og BPS/bonus identiske. 48 spillere fik ændrede pointtræk |
| TS · ρ = 0,90 | 68,0747 | 4,6500 | MM og PM genbrugt. Forskellig transfersti og fire ekstra hitpoint i GW15 for dette syntetiske hold |

Den lokale browser genererede selve anmodningen på 45 minutter. Workerforløbet tog ca. 37 sekunder i den kørsel og returnerede run-ID `c0e51c3328fa1b04c94fdcfa7dc9ec70d80e68d820b1a92c1097a1acfd41e999`. Browseren afviste en ændret signatur og viste derefter artefaktets faktiske xM og xP, begge kurver, numeriske spor og resultatet for TS. Det målte eksempel beskriver en interventionsrespons. Arkivet indeholder ingen samtidige, verificerede GW13–18-labels til at score disse kørsler. Samme konfiguration gav samme kvittering ved gentagelse. Reference → TS → reference beholdt kamp- og ugeartefaktets identitet. [Beregningsindeks og kvitteringer](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/workspace/index.json)

Det samme forløb blev gentaget fra den publicerede adresse. Den lokalt kørte genberegning fra det publicerede download tog 65,8 sekunder og returnerede samme run-ID. Den signerede import, kurverne, konsekvenserne og den historiske scoring bestod i Chromium ved 1440 og 390 px. Publiceringskontrollen matchede 24 Lab-filer og seks produktionschecksums. [Pages-kørsel](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46502127966)

## Originale prognoser og officielle udfald

Evalueringen indeholder 2.679 kvalificerede spiller–kamp-rækker fra GW8–11. Originalerne er bundet til forecast-commits, cutoff, deadline, publiceringstidspunkt, prognosehash, spiller-UUID og kamp-UUID. De 40 afsluttede kampe kommer fra den ugentlige rapports checksummede udfaldsrevision. Der er nul datarækker med manglende endeligt udfald i dette vindue. GW12 og senere er uden for den frosne historiske visning. Den præregistrerede evaluering af MM/PM og TS har fortsat sit eget datagrundlag og sin egen protokol.

| Startchance, GW8–11 | N | Brier | Log-loss |
| --- | ---: | ---: | ---: |
| Alle spillere | 2.679 | 0,07502848 | 0,24261818 |
| Raya | 4 | 0,00122467 | 0,03391140 |
| Arsenal | 116 | 0,10039536 | 0,31216453 |

Browseren kontrollerede aggregaterne mod de originale sandsynligheder og udfald på alle tre kohorter. Sammenfaldende filtre vælger den samme række én gang. Tomme udsnit viser manglende score. `a07e8f7a` leverer scoring og kalibrering, herunder log-loss-afgrænsning 10⁻⁶. Den ældre ugentlige rapport bruger 10⁻¹² til log-loss. Brier for startchance og begge MAE’er matcher den oprindelige rapports ugeaggregater. 183 arkiverede sandsynligheder blev korrigeret for roundoff alene ved scoring, højst 3,109 × 10⁻¹⁵, med tolerance 10⁻¹². Det originale arkiv bevares. Fysisk minutprognose og officielt FPL-minutur er eksplicitte ved evaluering af minutter. Små kohorter vises deskriptivt med N. [Ugentlig rapport ved fast commit](https://github.com/pdamkier-del/fpl-analytics-app/blob/bd605c60bf35f0b39c1ceb1ac85561b5869fd1de/app/mm-preview/weekly-review/report.json)

## Reproducer build og accepttests

Brug samme opsætning som det matematiske bibliotek. Generér kataloget og installer KaTeX og Playwright som dokumenteret. Git-objekterne for den tidligere rapport og dens fire forecast-commits skal være tilgængelige lokalt. En almindelig, fuld klon med de relevante branches kan bruges.

```sh
python -m model_lab.engine.workspace --paths "$LAB_TMP/paths.json" examples --out "$LAB_TMP/computed"
python -m model_lab.site.evaluation --out "$LAB_TMP/historical.json"
python -m model_lab.site.export_data --paths "$LAB_TMP/paths.json" --library "$LAB_TMP/library.json" \
  --inputs "$LAB_TMP/gw13-original-public-b-inputs.zip" --runs "$LAB_TMP/computed" \
  --history "$LAB_TMP/historical.json" --out "$LAB_TMP/data"
LAB_SOURCE_REVISION="$(git rev-parse HEAD)" node model_lab/site/build.cjs \
  "$LAB_TMP/library.json" "$LAB_TMP/pages/model-lab" "$LAB_TMP/data"
```

For at køre den fulde browseraccept genereres et separat lokalt Ed25519-nøglepar med navnene `private.pem` og `public.pem` i `$LAB_TMP/offline`. Det signerede resultat skrives til den samme mappe af browserkørslen. Den kontrollerer request, beregning og import på desktop og bruger de samme bytes på mobil. Angiv `LAB_OFFLINE_FILES` for at teste signeret import mod den publicerede adresse med det allerede beregnede resultat. `LAB_OFFLINE_MODE=execute` gentager selve den lokale beregning.

```sh
python -m http.server 18105 --bind 127.0.0.1 --directory "$LAB_TMP/pages"
```

```sh
LAB_URL=http://127.0.0.1:18105/model-lab/ node model_lab/site/test.cjs
LAB_URL=http://127.0.0.1:18105/model-lab/ LAB_OFFLINE_FILES="$LAB_TMP/offline" \
  LAB_RUNTIME="$LAB_TMP/paths.json" LAB_OFFLINE_MODE=execute node model_lab/site/test_workspace.cjs
FPL_WORKSPACE_EVIDENCE="$LAB_TMP" FPL_EXPLORER_RUNTIME="$LAB_TMP/paths.json" FPL_EXPLORER_DATA="$LAB_TMP/data" \
  python -m pytest -q model_lab/site/test_export.py model_lab/site/test_workspace.py
```

De oprindelige detaljerede TC-scenarier og de historiske GW13–18-etiketter for hypotetiske kørsler er fortsat utilgængelige. Feltlisten er fase 1C’s allowlist, og en ny parameterfamilie kræver sin egen godkendte matematiske port. [Masterplan](../../MODEL_LAB_MASTERPLAN.md)
