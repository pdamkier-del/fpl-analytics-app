# MM, PM og TS i Model Lab

Fase 1C introducerer en isoleret, eksekverbar offline sti for det originale GW13–18-arkiv og syntetisk manager-state. Reproduktionskommandoer og godkendelsesgrænser står i auditten. [Fase 1C](PHASE_1_AUDIT.md#fase-1c--matematisk-kontrol-og-isoleret-eksekvering)

Biblioteket beskriver den aktive B-minut- og pointkæde ved `161b67b6fb8786a38e78c245b92a03ad841575d8`. Versionsstyrede definitioner, direkte afhængigheder, tidslag, parametre og forskningsspørgsmål ligger i `mm/catalog.json`. `mm/operator.json` beskriver stadierne og den frosne kontrakt. Værktøjet afleder indirekte input, kildefunktionsindeks og en offentlig biblioteksvisning fra de samme poster. P, Q, S og C er kvalificeret pr. stadium. Taktisk rolle-q og målmandsreservevægt har egne identiteter.

Arbejdet beskriver den frosne matematik, afgrænser dens datakilder og tester en offline Python-adapter. Genberegningen bruger offentlig historik og de ægte mellemprodukter fra v2, PR4 og PR8, genestimerer PR9 og anvender den oprindelige taktiske, fysiske og fælles MM/PM-vej. Den mulige oversættelse fra regulært kampur til FPL-minutter og providerens generiske tackle-alias er eksplicit ukendte. Kataloget klassificerer funktionelle relationer. Det indfører ingen ny antagelse om statistisk uafhængighed.

## Resultat for GW13–18

Genberegningen dækkede 60 kampe, 4.044 spiller–kamp-rækker og 24.000 fælles tidslinjer. Den frosne runner og adapteren gav eksakt samme start- og cameo-sandsynlighed, betingede varigheder, minutmiddel, minut-PMF, målmandsfordelinger, vægtede opstillinger, tidslinjer og PM-træk. De arkiverede numeriske felter og alle publicerede matches med 400 minut- og pointtræk havde nul afvigelse. Adapterens testtolerance var nul. Den særskilte PMF-identitetskontrol brugte 1e-8 for numerisk roundoff og fandt en største afvigelse på 6,73e-14 minutter.

PR9-inputforberedelsen blev også kørt uafhængigt via adapteren og den direkte kode. Før opdeling pr. kamp var de komplette datarammer og fit-metadata eksakt identiske. Fuld matchberegning med traces tog 233,1 s direkte og 237,7 s via adapter, sekventielt i samme frosne runtime. Tallene beskriver denne kontrolkørsel. [Numerisk kvittering](mm/replay-evidence.json)

## Reproducer originalen

Den permanente GW13-forecastudgivelse identificeres af `mm/evidence.json`. Brug den eksisterende verificerede `integration/research-data/releases.py`-læser til at hente dens manifest og indhold. Gem originalens `publication.json` separat i ledsagermappen. Hent ligeledes publiceringens `gk-mm.json`, `forecast.json`, `index.json` og `evidence.json` fra den uforanderlige Pages-kilde `8c61c34f6df75f5382dc9b8294b47cb7c5fae76c` under `app/mm-preview/gk/`. Kontrollen kræver samme rå forecastbytes i begge kilder. [Forecast og kvittering](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164)

Det originale offentlige inputartefakt hedder `current-B-origin-input-evidence` (artefakt 15282746401 fra run 46191586235). ZIP-arkivets SHA-256 er `1c723a02214baf67df818d3e4514bc99b7b95bc6b0e3a54ddbcaa22236709375`. Alle ni inputhashes i forecastet verificeres igen. Målmandskvitteringen, den komprimerede nonpenalty-vægtfil og målmandstrupper kontrolleres mod forecastet. Actions har registreret udløb 28. december 2026. Forecast-Releasen rummer output, officielle snapshots og inputchecksums. Den separate input-Release bevarer nu de originale ZIP-bytes og checksumkvitteringen. [Oprindeligt producer-run](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46191586235)

Den separate input-Release har 34 filer, en erklæret ZIP-checksum og de ni forecastlinkede inputchecksums. Den blev uafhængigt genhentet over HTTPS og verificeret før PM-kørslen. Brug `archive_input` til både checksum-, format- og kildekontrol før udtræk. [Permanent input-Release](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-replay-input-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164)

Med Python 3.12, den frosne revisions `requirements-model-checkpoint.txt` og `pytest` kan kontrollerne køres med nedenstående stier. Gem det hentede inputarkiv og manifestet i `$LAB_TMP`, den verificerede forecast-Release i `$LAB_TMP/release` og ledsagerfilerne i `$LAB_TMP/companion`.

```sh
FROZEN=/path/to/frozen-161b67b6
MANAGER_RUNTIME=/path/to/b-manager-5984798a
LAB_TMP=/path/to/model-lab-work
TAG=fpl-replay-input-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164
gh release download "$TAG" --repo pdamkier-del/fpl-analytics-app --dir "$LAB_TMP"
python -m model_lab.pm.archive_input --zip "$LAB_TMP/gw13-original-public-b-inputs.zip" \
  --forecast-manifest "$LAB_TMP/release/manifest.json" --extract "$LAB_TMP/origin" --out "$LAB_TMP/input-readback.json"
cmp "$LAB_TMP/input-manifest.json" "$LAB_TMP/input-readback.json"
python "$FROZEN/scripts/restore_core_checkpoint.py" --out "$LAB_TMP/origin/work/core.sqlite3"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export OPENBLAS_CORETYPE=NEHALEM TZ=UTC
export NPY_DISABLE_CPU_FEATURES=AVX,AVX2,FMA3,AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL
FPL_FROZEN_MM="$FROZEN" FPL_TS_RUNTIME="$MANAGER_RUNTIME" python -m pytest -q model_lab/mm/test_operator.py model_lab/pm/test_pm_operator.py
python -m model_lab.mm.conformance --frozen "$FROZEN" --release "$LAB_TMP/release" \
  --companion "$LAB_TMP/companion" --out "$LAB_TMP/archive-check.json"
python -m model_lab.pm.replay --frozen "$FROZEN" --release "$LAB_TMP/release" \
  --origin "$LAB_TMP/origin" --companion "$LAB_TMP/companion" --out "$LAB_TMP/pm-replay-check.json"
```

En målrettet kontrol kan vælge `--fixture live-2026-27-fpl-121`. Den anvender stadig kampens ordinal fra det fulde originale vindue og samme RNG-sekvens inden for kampen. Sammenlign de lagrede receipter uden de blotte wall-clock-målinger. `mm/replay-evidence.json` viser aktuelle resultater, tolerancer, inputdækning samt identiteten af opstillingsblandinger og fulde tidslinjer. Analytisk MM og de diskrete PM-draws deler scenarieindeks. Publicerede fordelinger er empiriske modeloutput. Prædiktiv kalibrering og samtidige prospektive forsøg ligger uden for denne leverance.

## Byg og test Mathematical Library og Model Explorer

Den statiske side bruger katalogets kanoniske definitioner, relationer, operatorregistre og fase 1C-evidens. Bibliotekets egne verifikationsstatusser betyder kildeanker, semantisk bevis eller eksekverbar port. Arkiveksporten binder hver numerisk kolonne til en eksisterende definition og udgiver de originale draw-vektorer én gang pr. kamp. JavaScript indlæser kamp- og spillershardene efter behov og kontrollerer checksums. KaTeX genererer MathML i buildet.

Brug den verificerede forecast-Release, det permanente ZIP og ledsagerfilerne fra afsnittet om reproduktion. Angiv de to rene reference-worktrees og de samme fem stier som i [audit-runbooken](PHASE_1_AUDIT.md#reproducer-fase-1c). Webeksporten behøver den checksummede ZIP og companion-filerne. Den behøver ikke det restaurerede SQLite-checkpoint eller en ny modelkørsel.

```sh
python -m model_lab.catalog --frozen "$FROZEN" --manager-runtime "$MANAGER_RUNTIME" --out "$LAB_TMP/library.json"
python -m model_lab.site.export_data --paths "$LAB_TMP/paths.json" --library "$LAB_TMP/library.json" \
  --inputs "$LAB_TMP/gw13-original-public-b-inputs.zip" --out "$LAB_TMP/explorer-data"
npm install --prefix "$LAB_TMP/site-deps" --cache "$LAB_TMP/npm-cache" --ignore-scripts katex@0.16.27 playwright@1.56.1
export NODE_PATH="$LAB_TMP/site-deps/node_modules"
LAB_SOURCE_REVISION="$(git rev-parse HEAD)" node model_lab/site/build.cjs \
  "$LAB_TMP/library.json" "$LAB_TMP/pages/model-lab" "$LAB_TMP/explorer-data"
FPL_EXPLORER_RUNTIME="$LAB_TMP/paths.json" FPL_EXPLORER_DATA="$LAB_TMP/explorer-data" \
  python -m pytest -q model_lab/site/test_export.py
python -m http.server 18103 --bind 127.0.0.1 --directory "$LAB_TMP/pages"
```

Kør `LAB_URL=http://127.0.0.1:18103/model-lab/ node model_lab/site/test.cjs` i en separat shell. Sæt `BROWSER_PATH` hvis Chromium har en anden sti. Brug den samme test med den publicerede URL til readback. I et miljø hvor Chromium mangler miljøets proxy-CA kan `LAB_OS_TLS=1` hente de publicerede bytes gennem systemets verificerede TLS-kæde, mens browseren kører den samme test på Pages-adressen. Den syntetiske testdefinition tilføjes i browserens testrespons og undersøges med samme kode som resten af biblioteket. Sæt `LAB_SYNTHETIC_URL` for også at kontrollere et separat build fra et katalog udvidet ved kilden.

Det offentlige bibliotek dækker 730 definitioner og 2.291 kanter og registrerer særskilt 174 semantisk verificerede felter og 207 verificerede kanter. GW13–18-originen dækker 674 spillere, 20 klubber, 60 kampe og 4.044 spiller–kamp-rækker med 400 fælles scenarier. Spillerprofilerne viser desuden 7.506 historiske identitetsmatchede observationer samt 3.454 klassificerede starterroller for 459 spillere. Kampens arkiverede måltal vises som totaler over draws. Hændelsestid og -rækkefølge pr. draw, de særskilte fittede holdstyrkekoefficienter og det originale TC-full-half-input er utilgængelige. Arkivet indeholder én original forecast-origin. Nye origins kræver verificerbare forecasthashes og kompatible spiller- og fixture-nøgler.

Pages-branchens `app/model-lab/` indeholder det deterministiske build med `publication.json`. Publiceringen bruger dokumentationsworkflowets Model Lab-job, der henter den validerede artefakt for det B-forecast, som Pages aktuelt serverer. Jobbet ændrer kun `model-lab/` i pakken, sammenligner alle øvrige filer før upload og kontrollerer de serverede forecasts, publiceringsmanifestet og Transfers-HTML efter deploy. Replayet og browserens udvidelse af enkelte beregningstrin bruger eksisterende arkivmellemprodukter. [Publiceringskontrol](site/publish.py) · [Eksisterende Model Lab-adresse](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/)

## PM-resultat og katalogdækning

Før TS-integrationen havde PM 301 opslag i 24 grupper og 13 beregningsstadier. Der er 11 frosne parameterfiler med verificerede paths, checksums og valgte værdier. MM har 268 opslag og 16 stadier. Grafen for MM/PM havde 515 entydige definitioner og 1.801 direkte afhængigheder. 70 definitioner var fælles, herunder otte matematiske funktioner. Fem definitioner var eksplicit ukendte på tværs af bibliotekerne. [Fælles bibliotek](shared.json) · [PM-katalog](pm/catalog.json)

På alle 60 originalkampe var den frosne runner og PM-adapteren eksakt ens på 30 deltager-, hændelses- og scorefelter i 24.000 kampscenarier og 1.665.600 spillertræk inklusive målmandspuljen. Identiteten dækker tidslinjer, ordnede mål, assists, straffehændelser, redninger, DefCon, kort, selvmål, clean sheets, BPS, bonus og pointkomponenter. Alle 4.044 arkiverede spiller–kamp-rækker og deres minut-/pointvektorer matchede med nul afvigelse. Den direkte og adapterbaserede kørsel tog henholdsvis 272,5 og 296,8 sekunder i denne kontrol med hændelsesregistrering. [PM-kvittering](pm/replay-evidence.json) · [Fælles komposition](composition-gw13.json)

MM/PM-kørslen genberegner PR9, taktisk tildeling, målmandsvalg, minutprocessen og den frosne fælles kamp- og pointkernel. Holdintensiteter, individuelle rater, strafparametre, BPS-baggrund, de oprindelige MM-eksponeringer og færdige nonpenalty-vægte anvendes fra den originale arkiverede origin. Kataloget følger upstream-estimaterne til kilderne. Paritetstesten træner dem ikke igen. Eksakte rå BPS-/providerobservationer ud over inputkapslen ville kræve det fulde originale kildesnapshot til rådata-rebuild. [Inputkvittering](pm/input-archive.json)

## TS, komposition og kildegrænser

221 TS-poster i 16 grupper dækker alle 160 oprindelige poster fra `277856ce`, herunder de 122 uden eksplicit afhængighedsstatus. Kortlægningen bevarer de oprindelige IDs i `inventory_mapping`. Én arkivdefinition er eksplicit ukendt for den aktuelle origin. Den samlede graf har 729 entydige definitioner, 2.295 direkte afhængigheder og 43 stadier. 82 definitioner er fælles, herunder 18 matematiske funktioner. De 303 PM-poster omfatter nu to referencer til de fælles ugentlige point- og minutvektorer. MM's 268 poster og den underliggende fixture-tidslinje er bevaret. Ugesummerne bevarer samme draw-indeks og summeres over kampene i en GW. TS' element-ID og fastlåste pris, den kanoniske spiller-UUID og historiske kilders positionskode har særskilte identiteter. [TS-katalog](ts/catalog.json) · [Fælles bibliotek](shared.json)

Den fastlåste forecastkæde ligger ved `161b67b6fb8786a38e78c245b92a03ad841575d8`. B-managerens aktive reference er `5984798ac567340f9693c489c24b08f7f0e7d26a`. Adapterne bruger de eksisterende operatorer med identiske inputs. Registreringen indeholder TS v3, v4.1, B-scoreren, FH, WC, BB, TC v2, chipkoordinatoren, WC/BB-opfølgningen, afregneren og tilstandsovergangen. TS v3 bruger rho 0,60. v4.1 bruger rho 0,90 i objektivfunktion og beam-rangering, mens kandidatlisten anvender 0,60 i begge arme. B scorer lovlige outfield-autosubs med fælles subset-feasibilitet pr. draw. Den historiske afregner bruger sekventielle udskiftninger i nomineret rækkefølge. Begge har særskilte katalogidentiteter. [Operatorregister](ts/operator.json) · [Komposition](ts/composition-gw13.json)

GW13–18-replayet bruger originale ugentlige PM/MM-vektorer, officielle snapshotpriser og to lovlige syntetiske starttilstande. Den oprindelige kode og adapteren sammenlignes med eksakt strukturel og numerisk lighed. Den aktuelle beregningsklokke `computed_at` er udeladt fra sammenligningen. Begge arme matcher opstilling, bænk, kaptajn, vice, score, overførsler, hits, bank, FT og hele stien. Den svage starttrup giver 13 transfers og 32 hitpoint i TS v3, samt 14 og 36 i v4.1. Fra det andet hold ruller begge i GW13 og GW14. Wildcard og Free Hit gav identiske hold og chipværdier, og den eksisterende WC/BB-opfølgning valgte GW14. En separat afregningsregression anvender checksumverificerede GW13-udfald fra 2025/26 med et syntetisk nomineret hold. De 1.200 afregningskontroller i GW13–18-kørslen bruger 400 **simulerede** spillerudfald og tre chipregler. [TS-replaykvittering](ts/replay-evidence.json)

Den fulde TC-paritet afventer verificerede originale vFinal-samples for GW13–19 og en kvittering med matchende cutoff og checksums. Prognose-Releasen, det permanente inputarkiv og den oprindelige publiceringsrevision har ingen matchende TC-kvittering eller fuld sampleserie. FH og WC anvender de eksisterende SciPy/HiGHS-grænser på henholdsvis 25 og 8 sekunder pr. kald. En gyldig incumbent kan derfor afhænge af solver og maskine, selv om gentagelsen på den testede Python 3.12, NumPy 2.3.5, SciPy 1.17.0 og pandas 2.2.3 var eksakt. Replayet holder priser faste gennem den hypotetiske sti og bruger original cutoff i workerens deadlinekontrol uden at ændre forecast eller skabe før-deadline-observationer. Kun vedvarende tilstand for første handling kan videreføres. [Original forecast-release](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164) · [Præregistreret prospektiv protokol](https://github.com/pdamkier-del/fpl-analytics-app/pull/66)

Det fremtidige private kompositionskald anvender det eksisterende Neon-register under `model_lab` med manuel autorisation og ejerisolation. Det gemmer verificerede, tilladte state-felter separat og refererer til de oprindelige forecast- og inputchecksums. Isolation og dubletbeskyttelse testes i midlertidig PostgreSQL. Produktion og observation vælger fortsat deres eksisterende operatorkontrakter.

### Reproducer TS

Kør TS i en separat Python-proces fra MM/PM, fordi de benytter hver sin fastlåste checkout og delvist samme Python-modulnavne. Brug det eksisterende permanente forecast og inputarkiv.

```sh
git worktree add --detach "$MANAGER_RUNTIME" 5984798ac567340f9693c489c24b08f7f0e7d26a
PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m model_lab.ts.replay \
  --manager-runtime "$MANAGER_RUNTIME" --release "$LAB_TMP/release" \
  --inputs "$LAB_TMP/gw13-original-public-b-inputs.zip" --out "$LAB_TMP/ts-replay.json"
python -m model_lab.ts.composition --manager-runtime "$MANAGER_RUNTIME" \
  --release "$LAB_TMP/release" --out "$LAB_TMP/ts-composition.json"
cmp "$LAB_TMP/ts-composition.json" model_lab/ts/composition-gw13.json
FPL_FROZEN_MM="$FROZEN" FPL_TS_RUNTIME="$MANAGER_RUNTIME" FPL_MODEL_LAB_FORECAST_RELEASE="$LAB_TMP/release" \
  python -m pytest -q model_lab/ts/test_ts_operator.py
```

Brug ved databasetesten `FPL_TEST_POSTGRES_URL` til en midlertidig lokal PostgreSQL og installer psycopg fra den fastlåste servicekontrakt. Sammenlign replaykvitteringernes alle felter bortset fra køretiderne. [Databasens eksisterende kontrakt](https://github.com/pdamkier-del/fpl-analytics-app/blob/5984798ac567340f9693c489c24b08f7f0e7d26a/service/neon_private_archive.py)

## Interactive Model Workspace

Tre fase 1C-indgreb kan sammenlignes med den frosne reference i samme Explorer. Arbejdsgangen for en ny konfiguration bruger en downloadet anmodning, den lokale isolerede runtime og en signeret resultatimport. De originale GW8–11-prognoser og endelige udfald giver en særskilt målevisning med spiller-, klub-, positions-, rolle- og periodefiltre. [Anvendelse, tal og verifikation](../docs/model-lab/WORKSPACE.md)
