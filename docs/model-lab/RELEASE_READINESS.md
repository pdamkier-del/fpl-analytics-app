# Model Lab · releasejournal

Opdateret 1. december 2026. Arbejdet følger issue #87. Måldatoen for fastfrysning er 15. december, perioden for uafhængig accept er 16.–18. december, og fristen er 19. december. Den forskningsmæssige reference er den frosne GW13–18-kapsel med 400 fælles scenarier pr. kamp. Oktoberdata har en selvstændig replaykontrakt. [Issue #87](https://github.com/pdamkier-del/fpl-analytics-app/issues/87) · [Arbejdsrækkefølge og handoff](https://github.com/pdamkier-del/fpl-analytics-app/issues/87#issuecomment-7314905248)

## Hvad forskerne kan bruge

| Adgang | MM og PM | TS | Lagring |
| --- | --- | --- | --- |
| Offentlig Model Lab-side | Inspicér bibliotek og scenarier. Se arkiverede interventioner. Filtrér originale prognoser og oktoberreplay mod endelige FPL-udfald. | Redigér og validér vægtkurver. Sammenlign publicerede chipfri planer med reference. Importér signerede, kompatible resultater. | Gem funktionsversioner, importerede forsøg og konklusioner i browserens lager. |
| Browser med privat lokal motor | Beregn en ændret fysisk startminutparameter, den godkendte PM-regel for fremmødepoint eller begge. Med de verificerede oktoberdata kan fælles rolletildeling genberegnes og evalueres historisk. | Beregn godkendte formler og flere TS-varianter på samme syntetiske hold. Se seksugersplan, fordelinger, opstilling, kaptajn, xP, hits, FT og bank. | Læs signerede resultater, forsøgshændelser og konklusioner fra en privat mappe efter reload og genstart. Hver forsker bruger sin egen mappe og startadresse. |
| API, CLI og GitHub Actions | Brug CLI/API til samme Workspace- og oktoberkontrakter. | Brug samme runner til at indsende et versionsstyret batchforslag, læse status og verificere resultat. GitHub Actions tester én ny TS-kandidat på offentlige input ved kodeændringer. | Lokalt ligger resultater og konklusioner på disk. CI opbevarer kun den offentlige testkvittering i 30 dage. |
| Afventer | Uafhængig historisk PM-genberegning, en parret historisk MM×PM-serie og en hosted beregningskonto til forskere. | Fuld historisk seks-GW-afregning og TC med originale full-half-scenarier. | Synkronisering på tværs af enheder kræver en autentificeret, ejerisoleret tjeneste. Den lokale motor bruger ingen live database. |

Den faktiske offentlige side blev den 1. december fundet på version `07c8600b69deab098737947bb10165cd2f146f38`, hvor Experiment Labs arkiv svarede 404 efter den automatiske teamnyhedskørsel. Det eksisterende Pages-overlay gendannede PR #86 med kilde `24a29dfd78b4752af2a087cb786f67027a635195`, aktivcommit `68326f3c9555405490699797e187478d3ea5afaa` og manifest-checksum `46d6610f3c584aec32611dcb24a58e3e1a5387732181056a94ca5a78fb10df10`. Efter gendannelsen bestod arkivvisningen af ægte MM- og TS-kørsler ved 1440 og 390 px. Alle seks produktionschecksums matchede. Det afgrænsede bevarelsesforslag i draft PR #88 bevarede 778 Lab-filer og 3.879 øvrige filer byte for byte i en kopi af den virkelige publiceringskilde. Det eksterne B-job stoppede ved `No verified match context` før denne nye kontrol. Den planlagte opdatering er derfor fortsat en releaseblokering. [Model Lab](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/) · [Gendannelse](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46672949412) · [Draft PR #88](https://github.com/pdamkier-del/fpl-analytics-app/pull/88) · [Preflight](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46674169658)

## Referencegrundlag

| PR | Verificeret revision | Leverance og grænse |
| --- | --- | --- |
| [#80](https://github.com/pdamkier-del/fpl-analytics-app/pull/80) | `9e1c430344846fdedba6a8b5924ccdcbc83187e9` | Uafhængig audit. Semantisk korrekthed og faktisk sammensætning skal verificeres særskilt fra kildeopslag. |
| [#81](https://github.com/pdamkier-del/fpl-analytics-app/pull/81) | `8a3eda502d040880ce87556e519957af05fdd262` | Typed porte, signerede artefakter og isolerede workers. Aktivt katalog har 730 definitioner og 2.291 kanter. Auditens semantiske omfang er 174 definitioner og 207 kanter. |
| [#82](https://github.com/pdamkier-del/fpl-analytics-app/pull/82) | `01178511d50c5d5453d513e8eb6a704d564c91a3` | Library og Model Explorer har samme versioner og kildehenvisninger som beregningskæden. |
| [#83](https://github.com/pdamkier-del/fpl-analytics-app/pull/83) | `f99da30d1148b4f7ec9a15b39a185ff80b1a5189` | Workspace viser signed replay for tre godkendte ændringer. Historiske originaler har 2.679 scorede spiller–kamp-rækker. |
| [#84](https://github.com/pdamkier-del/fpl-analytics-app/pull/84) | `69ac399e2ea9ed19f4f51fe8b76843bd2de24ab2` | Oktober-B kan reproduceres på 2.002 rækker med fælles officielle udfald. Historisk TS-afregning afventer data og kompatible armtilstande. |
| [#85](https://github.com/pdamkier-del/fpl-analytics-app/pull/85) | `33b09f3c1c68239fb404627a0d04ad287a9bc2ac` | Builder kan anvende en valideret vægtfunktion i TS og en versioneret rolletildelingsstyrke i det retrospektive MM-replay. |
| [#86](https://github.com/pdamkier-del/fpl-analytics-app/pull/86) | `ab871740311b417ef385b48d1062732a1f33e06f` | Experiment Lab og forskningslog har signerede, afgrænsede forsøg og eksplicit dækning. Uafhængig hosted eksekvering er endnu åben. |

Den private GW13-beslutningsanalyse blev gendannet fra dens originale forecast, modelrevisioner, scenarier, holdtilstand og gemte resultater. En ejergodkendt genlæsning reproducerede begge låste beslutningsstier og begge kortscenarier. Materialet ligger uden for GitHub og Pages.

## A1–A12

PASS gælder den afprøvede kontrakt i kolonnen. PARTIAL markerer en fungerende del med en restopgave. BLOCKED kræver en separat forudsætning. Ingen af resultaterne udvider den godkendte brug af katalogets operatorer. [Kriterier og testkrav](https://github.com/pdamkier-del/fpl-analytics-app/blob/b1358f86e1f2d44363dd9cf0e2ed2874d71c5142/docs/model-lab/P4_P5_ACCEPTANCE_HANDOFF.md#p5-acceptance-matrix)

| Gate | Status | Evidens, afgrænsning og næste accepttest |
| --- | --- | --- |
| A1 · Reference og reset | PASS | Library, Workspace og Builder genåbner reference-ID `3db1f2451e64`, gemmer nye uafhængige konfigurationer og resetter til samme formel, data og visning. En ændret editor viser afventende status til signeret resultat. Genkør `test_workspace.cjs` og `test_builder.cjs` i en ny browser. |
| A2 · Bindende matematik | PASS | Den begrænsede parser afviser ugyldig AST, enhed, domæne og ukendte parametre. Fase 1C afviser ugyldige porte, forkerte draw-identiteter, fremtidige labels og ukendte versioner før numerisk worker. `test_builder.py`, `test_builder.cjs` og negativ fase 1C. |
| A3 · TS-regenerering | PASS | Lokal browser kørte ρ = 0,735 og en syntetisk seksugersplan. Builder genberegnede også en brugerdefineret blanding af to eksponentialfunktioner på 1440 og 390 px. API gav samme signerede resultat ved identisk anmodning. Kandidat og reference delte kamp- og ugeartefakter. Eksakte .60/.90-referencestier bruger samme shortlist. Genkør `test_local.cjs` og den offentlige CI-test. Historiske sæsonpoint forbliver uafregnede. |
| A4 · Godkendt prognoseintervention | PASS | En ny fysisk startminutændring og +1 fremmødepoint kørte hver for sig og sammen i browseren. PM-ændringen bevarede MM-tidslinjen og kamphændelserne. Den kombinerede kørsel bevarede MM-armens tidslinje og hændelser og ændrede pointsøjlerne. Referenceplan, spillerresultater og scenarier matchede arkivet. `test_local.cjs` og fase 1C. |
| A5 · Historisk evaluering | PASS | Releasekandidaten dækker 3.353 originale GW8–12-rækker og 2.002 retrospektive GW6–8-rækker. Begge serier afstemmes mod deres officielle udfald. Browserens Brier og log-loss kontrolleres uafhængigt for hele populationen, Raya, Arsenal og den tilføjede GW12. En ny browserkørsel med MM-styrke 0,63 brugte samme historiske etiketter for 667 GW7-rækker. `test_workspace.cjs`, `test_historical.cjs`, `test_builder.cjs`, `test_historical.py` og `test_local.cjs`. |
| A6 · Batch og budget | PASS | Reference og kandidater deklareres før start. Det eksisterende P4-arkiv har to faktiske batches og en afvist vægt. Ny TS-browserkontrol og GitHub Actions gennemførte et andet batchforslag med samme protokol. Genkør `test_experiments.py`, `test_experiments.cjs`, `test_local.cjs` og workflowet. |
| A7 · Forskningslog | PASS | Frisk browser og genstart af processen gendannede samme signerede resultat, forsøgsnummer og konklusion fra disk. Den foregående startnøgle blev afvist efter genstart. To private arbejdsområder afviste adgang til hinandens job. Signaturmutation, dublet, afbrydelse og genforsøg er testet. Afgørelsen dækker lokalt permanent lager. Hosted synkronisering er en selvstændig afgrænsning. |
| A8 · Interaktion og usikkerhed | PARTIAL | Oktober-ablation og TS-følsomhed anvender faktisk udfald og faktisk modellering. De syntetiske numeriske orakler afprøver 2×2-interaktion og bootstrap. Tre historiske origins giver intet understøttet usikkerhedsinterval, og den kombinerede MM/PM-port ligger på ét hypotetisk fixture. Næste datagate er en fuldt parret historisk prognoseport med forhåndsfastlagt dækning. `test_experiments.py`. |
| A9 · Cache og invalidering | PASS | En TS-ændring beholder kamp-, uge- og shortlistidentiteter. Efter genstart tog et nyt manifest med samme to konfigurationer 17,520 s, startede ingen numeriske trin og gav identiske artefakter og seksugersplaner. Inden for samme kørsel måltes samme reference til 7,196 s ved diskgenlæsning og 1,059 s i hukommelse. Nyt owner- eller miljøfingeraftryk og ændrede bytes afvises. Historiske filtre starter ingen worker. `test_stage_cache.py`, `test_local.cjs` og `test_experiments.cjs`. |
| A10 · Brugeroplevelse | PARTIAL | Chromium ved 1440 og 390 px gennemgik de nuværende publicerede visninger og den lokale releasekandidat med tastatur, navigation, tomme data, signaturafvisning, import, afbrydelse og responsiv grafik. Releaseaccept kræver en frisk gennemgang af det endelige Pages-overlay og to forskeres selvstændige opstart ud fra denne guide. |
| A11 · Isolation og produktionssikkerhed | PARTIAL | Det gennemførte overlay og den uafhængige readback matchede alle seks produktionschecksums. Frosne model- og forsøgsdefinitioner forbliver på de samme commits. Loopback, fremmed origin, ejergrænser, trackgrænser og checksums er testet. To eksisterende registertests bestod mod en disponibel PostgreSQL med syntetiske data. Den automatiske publiceringskæde skal bestå bevarelsesgaten med den faktisk anvendte drift. |
| A12 · Reproduktion og rollback | PARTIAL | Installationen fra en tom mappe verifierede GW13-referencekapslen. Den signerede CI-kvittering og den lokale uafhængige replay identificerer den samme B-runtime. Efter en faktisk 404 blev den foregående kendte publicering gendannet og genlæst. Endelig gate kræver den udgivne kandidatrevision og uafhængig accept. |

Releaseansvarlig verificerer publicering, rollback og produktionschecksums. Forskerne gennemfører henholdsvis MM/PM- og TS-forløbet fra ny browser og signerer deres accept uafhængigt. Ved afvigelser går en reproduktionskvittering med eksakt reference, konfiguration og version tilbage til issue #87.

## Officiel historisk udvidelse

GW12 tilføjer 674 rækker på ti færdigregistrerede Premier League-kampe. Det originale cutoff var 27. november kl. 12.01 UTC. Forecast blev publiceret kl. 13.01 UTC før deadline kl. 18.30 UTC. Den frosne labelrevision `9fd129daa16bb5cf5bdc56afb49ae5229b408e8d52dc093388445a157f0034e0` er fra rapportens dataopsamling 30. november kl. 22.07 UTC. Start-Brier på 0,0800286746 og MAE blev afstemt med den ugentlige rapport. Model Lab viser log-loss på 0,2472876617 med sin eksisterende afgrænsning på 10⁻⁶. Den ugentlige scorer bruger 10⁻¹² og giver 0,2472873961 på samme rækker. [Original publikationsrevision](https://github.com/pdamkier-del/fpl-analytics-app/tree/34dcf8d7a203494d787140953f03008f450443e2/app/mm-preview/current) · [Ugentlig rapport og labelrevision](https://github.com/pdamkier-del/fpl-analytics-app/tree/8c1e33e9bc3cd05e01b95e382caf9a27beac603f/app/mm-preview/weekly-review)

De 2.679 tidligere rækker beholdt præcis samme nøgler, prognoseværdier, udfald og tab. 40 all-zero-labels fik en direkte officiel kampregistrering med samme tal. Den særskilte oktoberreplay, dens labelrevision og Experiment Labs signerede resultater er byteidentiske. GW13 har et verificeret originalforecast og afventer officielle slutudfald. [Scorer og versionsvalg](../../model_lab/site/evaluation.py)

## Start egne beregninger

Brug et checkout af `model-lab/release-readiness` med Git, GitHub CLI med læseadgang til de offentlige Releases, Python 3.12, Node.js 22 eller nyere og OpenSSL med Ed25519. Kørslen er afprøvet på Linux. Start med en ny mappe, og behold arbejdsområdet uden for checkoutet. To forskere kan bruge samme offentlige reference og hver sin private mappe. Brug på hver sin maskine eller under hver sin OS-konto for at isolere filerne.

```sh
umask 077
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.3.5 pandas==2.2.3 scipy==1.17.0 scikit-learn==1.8.0
LAB_ROOT="$(dirname "$PWD")/fpl-lab-research"
mkdir -m 700 "$LAB_ROOT"
npm install --prefix "$LAB_ROOT/deps" --ignore-scripts katex@0.16.27
NODE_PATH="$LAB_ROOT/deps/node_modules" python -m model_lab.site.prepare_local "$LAB_ROOT/reference"
python -m model_lab.site.local --site "$LAB_ROOT/reference/model-lab" \
  --paths "$LAB_ROOT/reference/paths.json" --state "$LAB_ROOT/research" --port 0 > "$LAB_ROOT/runner-address" &
```

Åbn adressen fra `runner-address` i browseren på samme computer. Startadressen er din private nøgle til denne proces. Browserens adressefelt fjerner nøglen ved indlæsning. Efter en genstart gælder adressen fra den nye proces. Behold arbejdsområdet og den samme `--state` for at genåbne tidligere resultater. Lav eventuel sikkerhedskopi af mappen i et privat lager, der bevarer ejeradgangen. Undlad at lægge den i GitHub.

- **MM og PM**. Åbn Model Workspace, vælg kamp, spiller og en af de godkendte interventioner. Angiv fysiske startminutter inden for [1, 90] eller anvend +1 fremmødepoint på det valgte kampscenarie. Den kombinerede intervention følger samme kontrakter. Kørslen bevarer 400 træk i kampens originale rækkefølge. Sammenlign ændrede spillerprognoser på de samme akser, og gennemgå de strukturelle konsekvenser i TS.
- **TS**. Åbn Mathematical Builder, vælg en formel og brug `k = 0…5`. Vægtene er dimensionsløse, ligger i [0, 1], starter ved 1 og er ikke-stigende. Klik **Anvend funktionen på TS** og derefter **Kør beregning**. Brug **Brug funktionen i et forsøg** for at fastlægge reference og flere kandidater i Experiment Lab.
- **Historisk MM**. Gendan GW6–8 med de eksisterende scripts. Giv derefter `--history-config` en JSON-fil med absolutte stier til `runtime`, `capsules`, `references`, `history` og `repo`. `runtime` er den låste oktoberworktree, `capsules` de verificerede input, `references` arkivreplayets output, `history` den frosne scoreprojektion `replay-scores.json`, og `repo` dette checkout med de refererede Git-objekter. Vælg **Nyt MM-forsøg** og afgræns origins og population. [Historiske kapsler og reproduktionskommandoer](HISTORICAL_ENGINE.md#reproduktion)

TS optimerer summen af vægtet forventet holdscore minus udiskonterede officielle hits og den eksisterende usikkerhedsbuffer. Med $k$ som uge-offset, $S_k$ som scenariebaseret holdscore og $h_k=\max(0,t_k-FT_k)$ som betalte transfers er beregningens målfunktion $\sum_{k=0}^{5}(w_k\mathbb{E}[S_k]-4h_k-h_k)$. Kandidatgenereringen bruger 0,60 i alle arme. FPL's næste frie transfers følger $\min(5,\max(0,FT_k-t_k)+1)$. Banken opdateres med verificerede salgs- og købspriser gennem den låste økonomiovergang og eksisterende trup- og klubregler. Sammenlign valg, xP, risici, FT og bank på samme input. Målfunktioner med forskellige vægte har forskellige skalaer. Den officielle slutevaluering skal bruge faktiske nettopoint. [Workspace og beregningskilder](WORKSPACE.md) · [Builder og shortlistkontrakt](MATHEMATICAL_BUILDER.md) · [Frosne forsøg](EXPERIMENT_LAB.md)

CLI bruger samme API som browseren. Gem et forslag fra **Hent forslag til reproduktion**, eller brug `model_lab.experiments.manifest.example('ts')` til det verificerede offentlige eksempel.

```sh
python - "$LAB_ROOT/experiment-proposal.json" <<'PY'
import json
from pathlib import Path
import sys
from model_lab.experiments.manifest import example, weight_arm

proposal = example('ts')
proposal['candidates'] = [weight_arm(.73)]
Path(sys.argv[1]).write_text(json.dumps(proposal))
PY
python -m model_lab.site.local_client --url-file "$LAB_ROOT/runner-address" run \
  --method experiment --request "$LAB_ROOT/experiment-proposal.json" --out "$LAB_ROOT/result.json"
python -m model_lab.site.local_client --url-file "$LAB_ROOT/runner-address" status "$JOB_ID"
```

Etableret API er `/model-lab-runner/v1/` med `POST jobs`, `GET jobs/<id>`, `DELETE jobs/<id>` og `GET`/`POST jobs/<id>/notes`. Jobanmodningen består af `method`, `request` og `retry`. De godkendte metoder er `workspace`, `ts-function` og `experiment`. `GET jobs` viser fuldførte forsøg. `GET info` leverer den lokale verifikationsnøgle og tilgængelighed af historiske input. API'et har bindende loopback-origin og særskilt bearer for hver proces. Identiske fuldførte forespørgsler bruger oprindeligt job og resultat. Forsøg er afgrænset til 12 konfigurationer, én aktiv kørsel pr. mappe, 900 s samlet og højest 420 s pr. batchtrin. Workspace og Builder har 120 s pr. worker. JSON-input er op til 64 KiB. Cache er begrænset til 24 trin, 24 MiB pr. trin og 96 MiB i alt. Store originale prognoser og scenarier kommer fra deres eksisterende Releases. [Runner og CI](../../model_lab/site/local.py) · [Valideringsworkflow](../../.github/workflows/model-lab-release-validation.yml)

## Checkpoint og næste opgave

- **Kode og release**. Brug `model-lab/release-readiness` oven på PR #86. Valideringsworkflowets første fulde kørsel kørte et nyt TS-batch på det autentiske GW13-arkiv og matchede genlæst svar og upstream-identiteter. Den lokale rene browserkørsel målte mellem 29 og 81 sekunder for de nye processer, ved en maksimal målt worker-RSS på ca. 383 MiB. Miljøet var Linux x86_64, Python 3.12.14, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0 og Chromium 154. [CI-kvittering](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46677374484)
- **Publicering**. Reproducer det eksisterende preflight fra PR #88, når verificeret kampkontekst er tilgængelig. FotMob-endpointet til ligaoversigten svarede HTTP 401 ved lokal læsekontrol. Kontrollér en almindelig teamnyheds- og B-publicering mod den allerede publicerede Lab-revision, og sammenlign alle andre bytes med den validerede produktionspakke. Bevar rollback ved at bruge aktivrevisionen svarende til manifestet og samme `publish-parameter-explorer.yml`-overlay. Merge til `main` kræver særskilt godkendelse.
- **Data**. Tilføj først næste origin efter checksumverificeret final labelrevision. GW8–13 har 36 af 36 verificerede origin–mål-celler til plananalyse. Oktober har 3 af 18, og 2025/26-matricen mangler 196 celler. Fuld TS-afregning kræver desuden kronologisk versioneret armtilstand, priser og officielle udfald for hver beslutning. TC kræver fortsat de originale full-half-scenarier. Det særskilte prospektive run `46632318318` kørte kontrakttests. Dets scoringsjob var markeret `skipped`. [Dækningsmatrix](HISTORICAL_ENGINE.md#originaler-og-ts-dækning) · [Automatisk run](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46632318318)
- **Uafhængig accept**. Brug den samme offentlige demo med to friske forskerprofiler og tomt browserlager. Genkør `model_lab/site/test_local.cjs`, de eksisterende Explorer-, Workspace-, Historical-, Builder- og Experiment-suiter samt readback af de seks produktionsfiler. Offentlig hosting kræver målt løbetid, samtidighed og autentificeret ejeradgang på den valgte runtime. Det eksisterende gratis Render-miljø brugte 288,2 sekunder på sin chipfri produktionsprobe ved 0,15 vCPU. Kandidatens lokale workermåling kan derfor ikke bruges som responstidsmål for den service. [Render-udgivelsestest](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46180937107)
