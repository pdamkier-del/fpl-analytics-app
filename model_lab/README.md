# MM i Model Lab

Kataloget beskriver den aktive B-minutkæde ved `161b67b6fb8786a38e78c245b92a03ad841575d8`. Versionsstyrede definitioner, direkte afhængigheder, tidslag, parametre og forskningsspørgsmål ligger i `mm/catalog.json`. `mm/operator.json` beskriver stadierne og den frosne kontrakt. Værktøjet afleder indirekte input, kildefunktionsindeks og en offentlig biblioteksvisning fra de samme poster. P, Q, S og C er kvalificeret pr. stadium. Taktisk rolle-q og målmandsreservevægt har egne identiteter.

Arbejdet beskriver den frosne matematik, afgrænser dens datakilder og tester en offline Python-adapter. Genberegningen bruger offentlig historik og de ægte mellemprodukter fra v2, PR4 og PR8, genestimerer PR9 og anvender den oprindelige taktiske, fysiske og fælles MM/PM-vej. Den mulige oversættelse fra regulært kampur til FPL-minutter og providerens generiske tackle-alias er eksplicit ukendte. Kataloget klassificerer funktionelle relationer. Det indfører ingen ny antagelse om statistisk uafhængighed.

## Resultat for GW13–18

Genberegningen dækkede 60 kampe, 4.044 spiller–kamp-rækker og 24.000 fælles tidslinjer. Den frosne runner og adapteren gav eksakt samme start- og cameo-sandsynlighed, betingede varigheder, minutmiddel, minut-PMF, målmandsfordelinger, vægtede opstillinger, tidslinjer og PM-træk. De arkiverede numeriske felter og alle publicerede matches med 400 minut- og pointtræk havde nul afvigelse. Adapterens testtolerance var nul. Den særskilte PMF-identitetskontrol brugte 1e-8 for numerisk roundoff og fandt en største afvigelse på 6,73e-14 minutter.

PR9-inputforberedelsen blev også kørt uafhængigt via adapteren og den direkte kode. Før opdeling pr. kamp var de komplette datarammer og fit-metadata eksakt identiske. Fuld matchberegning med traces tog 233,1 s direkte og 237,7 s via adapter, sekventielt i samme frosne runtime. Tallene beskriver denne kontrolkørsel. [Numerisk kvittering](mm/replay-evidence.json)

## Reproducer originalen

Den permanente GW13-udgivelse identificeres af `mm/evidence.json`. Brug den eksisterende verificerede `integration/research-data/releases.py`-læser til at hente dens manifest og indhold. Gem originalens `publication.json` separat i ledsagermappen. Hent ligeledes publiceringens `gk-mm.json`, `forecast.json`, `index.json` og `evidence.json` fra den uforanderlige Pages-kilde `8c61c34f6df75f5382dc9b8294b47cb7c5fae76c` under `app/mm-preview/gk/`. Kontrollen kræver samme rå forecastbytes i begge kilder. [Forecast og kvittering](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164)

Det originale offentlige inputartefakt hedder `current-B-origin-input-evidence` (artefakt 15282746401 fra run 46191586235). ZIP-arkivets SHA-256 er `1c723a02214baf67df818d3e4514bc99b7b95bc6b0e3a54ddbcaa22236709375`. Alle ni inputhashes i forecastet verificeres igen. Målmandskvitteringen, den komprimerede nonpenalty-vægtfil og målmandstrupper kontrolleres mod forecastet. Actions har registreret udløb 28. december 2026. Den permanente Release rummer output, officielle snapshots og inputchecksums. Den indeholder ingen komplet rå inputpakke til denne genberegning. [Oprindeligt producer-run](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46191586235)

Fra en ren Python 3.12-installation med den frosne revisions `requirements-model-checkpoint.txt` og `pytest` kan kontrollerne køres med nedenstående stier. Udtræk det verificerede inputartefakt i `$LAB_TMP/origin`, den verificerede Release i `$LAB_TMP/release` og ledsagerfilerne i `$LAB_TMP/companion`.

```sh
FROZEN=/path/to/frozen-161b67b6
LAB_TMP=/path/to/model-lab-work
python "$FROZEN/scripts/restore_core_checkpoint.py" --out "$LAB_TMP/origin/work/core.sqlite3"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export OPENBLAS_CORETYPE=NEHALEM TZ=UTC
export NPY_DISABLE_CPU_FEATURES=AVX,AVX2,FMA3,AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL
FPL_FROZEN_MM="$FROZEN" python -m pytest -q model_lab/mm/test_operator.py
python -m model_lab.mm.conformance --frozen "$FROZEN" --release "$LAB_TMP/release" \
  --companion "$LAB_TMP/companion" --out "$LAB_TMP/archive-check.json"
python -m model_lab.mm.replay --frozen "$FROZEN" --release "$LAB_TMP/release" \
  --origin "$LAB_TMP/origin" --companion "$LAB_TMP/companion" --out "$LAB_TMP/replay-check.json"
```

En målrettet kontrol kan vælge `--fixture live-2026-27-fpl-121`. Den anvender stadig kampens ordinal fra det fulde originale vindue og samme RNG-sekvens inden for kampen. Sammenlign de lagrede receipter uden de blotte wall-clock-målinger. `mm/replay-evidence.json` viser aktuelle resultater, tolerancer, inputdækning samt identiteten af opstillingsblandinger og fulde tidslinjer. Analytisk MM og de diskrete PM-draws deler scenarieindeks. Publicerede fordelinger er empiriske modeloutput. Prædiktiv kalibrering og samtidige prospektive forsøg ligger uden for denne leverance.

## Byg og test den offentlige side

Biblioteket validerer samtlige kildeankre mod den frosne checkout og kontrollerer entydighed, eksisterende referencer, tidslag og cykler. KaTeX genererer statisk MathML under build. Den offentlige side læser samme-origin JSON og kræver kun statisk hosting.

```sh
mkdir -p "$LAB_TMP/site"
python -m model_lab.catalog --frozen "$FROZEN" --out "$LAB_TMP/library.json"
npm install --prefix "$LAB_TMP/math" --cache "$LAB_TMP/npm-cache" --ignore-scripts katex@0.16.27
NODE_PATH="$LAB_TMP/math/node_modules" node model_lab/site/build.cjs "$LAB_TMP/library.json" "$LAB_TMP/site/library.json"
cp model_lab/site/index.html model_lab/site/lab.css model_lab/site/lab.js "$LAB_TMP/site/"
python -m http.server 18081 --bind 127.0.0.1 --directory "$LAB_TMP/site"
```

Kør `node model_lab/site/test.cjs` med Playwright på `NODE_PATH`. Sæt `BROWSER_PATH` hvis Chromium har en anden sti. `LAB_URL` kan pege på den publicerede rute. Testen kontrollerer desktop, mobil, søgning, gruppe/type, MathML, grafnavigation, kildeankre, ukendte poster, paneler, sidebredde og GET-only-adfærd.

V1 ligger under `app/model-lab/mm/` på Pages-branchen. Den tidligere lokale Model Lab-side med skrivende backend-kald har en separat rute. Den nye publicering følger den eksisterende Pages-workflows release- og freshness-kontroller.
