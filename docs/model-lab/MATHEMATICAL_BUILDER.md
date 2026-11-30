# Mathematical Builder

Builder udvider den publicerede Historical Engine fra [PR #84](https://github.com/pdamkier-del/fpl-analytics-app/pull/84), commit `69ac399e2ea9ed19f4f51fe8b76843bd2de24ab2`. Den bruger det eksisterende bibliotek, arkivlæseren, plotkomponenten, Workspace-dispatcheren og de historiske scorer. [Åbn Mathematical Builder](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/builder/)

| Arbejdsgang | På Pages | Lokal, verificeret eksekvering |
| --- | --- | --- |
| TS-tidsvægt | Redigér formel og parametre, se MathML og LaTeX, sammenlign seks vægte, gem en version og gendan referencen. Se faktisk beregnede planer for 0,60, 0,90 og blandingen med `a=0.4, tau1=2, tau2=12`. | Hent anmodningen til en ny funktion, kør den frosne planner, og importér den signerede plan. |
| MM-rolletildeling | Vælg styrke. Se GW6–8-scorer for 0,50 og 0,75 med de eksisterende filtre og proveniens. Kontrolarmen uden rolletildeling har sin egen prognoseserie. | Genberegn og score styrker i intervallet [0,1] på verificerede oktoberorigins. Importér de signerede scorer. |
| Arkiver | Originale prognoser, begge tidligere oktoberarme, Workspace og Explorer er stadig tilgængelige. | Brug de eksisterende reproduktionskommandoer. |

Pages validerer matematik, viser arkiverede resultater, filtrerer scorer og verificerer signerede lokale resultater. Nye Python-beregninger foregår i brugerens lokale runtime. Gemte arbejdskonfigurationer ligger i samme browsers lager og knyttes til den immutable reference. En signeret import gælder den åbne fane. En valgt offentlig nøgle identificerer brugerens lokale underskrift. Browseren afstemmer konfiguration og fastlåst proveniens, og den genberegner scorer fra sandsynligheder og frosne udfald ved MM-import.

## TS-funktion og numerisk kontrakt

Katalogets `ts.weights`, `ts.weights_v41` og `math.power_discount` linker til editoren. Parseren omsætter formlen til et afgrænset JSON-træ. Brug `k` som dimensionsløst heltalsindeks, tal, navngivne skalare parametre, parenteser, `+`, `-`, `*`, `/`, `^`, `exp` og `log` eller `ln`. Skriv decimaltal med punktum. Funktioner kan kombineres ved indlejring og aritmetik. Kompileringen validerer operationer, aritet, parameterbrug, enheder og endelige reelle værdier. Addender skal have samme enhed. `exp` og `log` tager dimensionsløse argumenter. Resultatet skal være dimensionsløst og opfylde `1 = w(0) >= w(1) >= … >= w(5) >= 0`. Domænebeviset gælder de seks diskrete gameweek-offsets. Browseren viser forhåndsvisning og valideringsfejl, og Python genvaliderer anmodningen før processtart.

`b.ts.weight-function@1.0.0` bindes til match- og ugeportene i den eksisterende dispatcher. Den eneste nye numeriske binding er vægtvektoren for målfunktion og beam-rangering. Den oprindelige shortlist anvender de fastlåste 0,60-suffikser. For hver GW bruger planneren sin egen trupscore med autosubs og kaptajnfallback fra de fælles 400 træk. Den fratrækker officielle hits og den oprindelige usikkerhedsbuffer uden diskontering. Chips er slået fra. Dispatcheren afstemmer økonomi, roster, nominering, overgang og de seks shortlistforberedelser. Frossen MM/PM-kilde er `161b67b6fb8786a38e78c245b92a03ad841575d8`. Frossen TS-kilde er `5984798ac567340f9693c489c24b08f7f0e7d26a`. [Versionerede kontrakter og reference](../../model_lab/engine/operators.py)

Den vægtede planner reproducerede begge eksisterende planer eksakt på samme syntetiske hold og det originale forecast for GW13–18. Pariteten dækkede hele stien, målfunktionens værdi, lineup-ID’er og roller. Shortlistens suffikser og målgruppernes checksums var identiske på tværs af de tre publicerede konfigurationer og den lokalt indtastede blanding. Den publicerede blanding gav samme sti som 0,60. I browserforløbet blev `a` ændret til 0,1 og `tau2` til 40. Den signerede genberegning (`3630fe05edcc490bf0c8bb4a64d3b902d17a1c4bf0b902e21b3bc1d36702e6ff`) foreslog to køb i GW15 mod ét for referencen, med henholdsvis 4 og 0 hitpoint, og viste 56,685 mod 52,890 forventede point før hits. Fire af seks planrækker ændredes. Begge arme starter fra samme offentlige syntetiske tilstand. Forskellige vægtfunktioner giver hver sin målfunktionsskala. Tallene er planrespons på en arkiveret prognose. Historiske FPL-point er ikke afregnet.

Referencekørslen tog 34,0 s. Ny 0,90-konfiguration og publiceret blanding tog henholdsvis 19,7 og 21,2 s med de identiske MM/PM-kamp- og ugeartefakter genbrugt. Samme blanding igen tog 0,76 s og startede ingen numerisk worker. Cachen er lokal i den samme dispatcher og nøgles på operator, konfiguration, forældreartefakter og runtime. Den separat startede browseranmodning med egne blandingsparametre tog 37,4 s. En ny proces med samme anmodning returnerede byteidentisk signeret output og målte 391 MiB maksimal RSS for underprocesserne. [Planspor og målinger](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/builder/index.json)

## Historisk MM-styrke

Den eksisterende rollekernel bruger `logit(p_i) + styrke × rolleafinitet(i,r)` før den betingede tildeling af roller under de oprindelige spiller- og holdbegrænsninger. Kernelens domæne er endelige, ikke-negative styrker. Den versionerede researchport `b.mm-pm.historical-role-strength@1.0.0` afgrænser tilbuddet til [0,1]. Arkivets 0,50 reproducerede præcis alle 2.002 arkiverede skalarrækker samt kampaudit og Historical Engines genberegnede scenarievektorer for GW6–8. Aktiv styrke 0 bevarer rollefordelingens begrænsninger og opstillingssampling. GW7-prognose og vektorer ved 0 adskiller sig fra den separate kontrolarm, hvor rolleinput og styrke begge udelades. [Fastlåst rollekernel](https://github.com/pdamkier-del/fpl-analytics-app/blob/03d5c4d4777b44bc1d37884a1cf4dde106b45cab/src/fpl_v1_1_model/experimental_joint_role_assignment.py)

Styrke 0,75 blev genberegnet på alle tre verificerede oktoberkapsler og ændrede startchance og forventede minutter i 1.309 rækker samt forventede point i 1.450. Samme frosne kohorte, cutoff og officielle udfaldsrevision `b239c62613da3c3ea7131fdca15b829fa571ea9af28fc85db23e4dc8a4d8595c` bruges for begge modeller. Fælles træk og orden bevares inden for hver arm. Scores sammenlignes på det enkelte spiller–kamp-udfald. Kandidatkørslerne tog 36,7–41,3 s pr. origin i den målte batch. [Historisk styrkesammenligning](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/evaluation/?dataset=role) · [Kildekvitteringer og scorerækker](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/builder/role-scores.json)

| GW6–8, fælles N = 2.002 | Reference 0,50 | Kandidat 0,75 |
| --- | ---: | ---: |
| Brier, start | 0,081515 | 0,081170 |
| Log-loss, start | 0,269315 | 0,269104 |
| Log-loss, nul minutter | 0,387510 | 0,389510 |
| MAE, minutter | 11,96459 | 11,78805 |
| MAE, FPL-point | 1,10683 | 1,10194 |

Dette er udviklingsdiagnostik over tre origins. Effektens retning varierer mellem målene. Fysiske minutforventninger sammenholdes med officielle FPL-minutter. Originale før-deadline-prognoser og den tidligere retrospektive kontrol kan vælges separat i evalueringen. Oktoberdata har 3 af 18 forecastceller til en seks-GW TS-rulleafregning. Originale GW8–13-vinduer mangler verificerede, uafhængige TS-armtilstande. TC kræver fortsat de manglende originale full-half-træk. [Dækningsaudit](HISTORICAL_ENGINE.md#originaler-og-ts-dækning)

## Vurderede udskiftningspunkter

- **MM-historikvægte.** Det låste PR9-trin bruger `2^(-alder/180)` for et afgrænset sæt rollefeatures med kendthed før cutoff. Et skift ændrer både træningsfeatures og originfeatures før fit. Oktoberkapslens afledte tabeller kan ikke bruges til en korrekt re-vægtning alene. De indeholder fx den samlede vægt `history_n`, mens `role_available` dannes fra verificerede holdopstillinger, kendthed og samtidige skades-/karantænefakta i inputbyggeren. Handoffets vægtfunktion er derfor en mulig ny featureport, når præcis genopbygning af begge populationsdele er verificeret for den pågældende origin. Builder anvender den eksisterende rolleparameter efter denne forberedelse. [Frosset featurekode](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/scripts/current_b_features.py) · [Oprindelig featurebygger](https://github.com/pdamkier-del/fpl-analytics-app/blob/0b9a85436a6e4d89e757afa6431bb576d90b4b22/scripts/build_current_b_inputs.py)
- **PM-fordeling af mål i åbent spil.** Handoffets `goal_weights` blev verificeret på hele det originale GW13–18-arkivs målfordeling. Alle 4.044 spiller–kamp-rækker i 60 kampe matchede roster og audit-SHA `036b202e0932a68754969f33dd33c5fad20ee24ab91395bb21d81ca2f23e5173`. Frossen styrke 1 bevarer auditens eksakte vægte. Styrke 0,5 ændrede 4.044 ordinære målvægte med en største absolut vægtændring på 0,18678. En isoleret genberegning af Aston Villa–Fulham (GW13) reproducerede arkivets 400 fælles minut- og pointtræk for 62 spillere. Kun `ordinary_goal_weights` blev derefter erstattet i samme `run_shared_point_batch` med samme fixtureordinal og forberedte kilder fra `recover_prepared`. 27 spillere fik ændret xP, højst 0,055 point. Alle minutvektorer var identiske. En PM-port til signeret import og historisk parret scoring kræver en selvstændig kontrakt. [Fastlåst målfordeling](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/src/fpl_v1_1_model/experimental_nonpenalty_allocation.py) · [Referenceforarbejde](https://github.com/pdamkier-del/fpl-analytics-app/tree/b1358f86e1f2d44363dd9cf0e2ed2874d71c5142/docs/model-lab/reference_impl)

## Reproduktion

Brug Python 3.12 og de rene worktrees, arkiver og kapsler fra [Workspace](WORKSPACE.md) og [Historical Engine](HISTORICAL_ENGINE.md). Eksisterende runbooks producerer `paths.json`, `capsules/`, `replay/` samt katalog og publicerede P1/P2-projektioner. Genbrug én lokalt oprettet Ed25519-nøgle til signering og browserimport. Gem den private nøgle i en lokal fil.

```sh
umask 077
openssl genpkey -algorithm ED25519 -out "$LAB_TMP/local-private.pem"
openssl pkey -in "$LAB_TMP/local-private.pem" -pubout -out "$LAB_TMP/local-public.pem"

python -m model_lab.engine.builder --paths "$LAB_TMP/paths.json" run \
  --request "$LAB_TMP/ts-request.json" --signing-key "$LAB_TMP/local-private.pem" \
  --out "$LAB_TMP/ts-signed.json"

python -m model_lab.engine.historical_role --runtime "$HIST_RUNTIME" \
  --capsules "$LAB_TMP/capsules" --references "$LAB_TMP/replay" \
  --request "$LAB_TMP/mm-request.json" --out "$LAB_TMP/role-run"

python -m model_lab.site.historical_scores --runtime "$HIST_RUNTIME" --capsules "$LAB_TMP/capsules" \
  --replays "$LAB_TMP/replay" --role-replays "$LAB_TMP/role-run" \
  --signing-key "$LAB_TMP/local-private.pem" --out "$LAB_TMP/role-projection"
```

Til en historisk kørsel på én origin kan `--strength <værdi> --gw <6|7|8>` erstatte `--request`; giv da samme `--gw` til scoren. Importér TS i den anmodede funktion, og importer MM i den historiske prognoseserie for rolletildeling. Begge læser den valgte offentlige nøgle før den signerede fil. Pub-versionerne af de ældre Workspace- og P2-kørsler kan stadig bruges. `historical-scores/3.0` har en styrkebundet kvittering pr. origin og bevarer 2.0-importens hidtidige kontrol separat.

Til publicering produceres de tre TS-eksempler med `python -m model_lab.engine.builder --paths "$LAB_TMP/paths.json" examples --out "$LAB_TMP/builder"`. Eksportér de kendte P1/P2-data med `--builder "$LAB_TMP/builder" --role-scores "$LAB_TMP/role-projection/scores.json"`, hvor rolleprojektionen er den afstemte kørsel med `--strength .75` på alle tre origins. Kør den eksisterende `build.cjs` med præcis kildecommit. Det eksisterende Pages-job validerer manifestet og erstatter kun `model-lab/` i det validerede produktionsartefakt.

Den tidligere Historical Engine kan genskabes med `app/model-lab/` fra assetcommit `01999fe6b0bd43bc9762e72c200b9b3dbab7c40a` og Pages-input `fcd16077f4730680dba1a6ebd92d089a5ea6e51a`. Det tidligere manifest blev verificeret til SHA-256 `583b3849e6b920093aee87e1c16dec3a4553d5e5dd712ada684f06bb471822ea`. En tilbagerulning genbruger de samme produktionschecks.

Kør `pytest model_lab/site` med de verificerede arkiver, `FPL_BUILDER_EVIDENCE`, `FPL_HISTORICAL_RUNTIME`, `FPL_HISTORICAL_EVIDENCE`, `FPL_WORKSPACE_EVIDENCE`, `FPL_EXPLORER_RUNTIME` og `FPL_EXPLORER_DATA`. Kør også fase 1C og adaptertestene med den fastlåste runtime. `test_builder.cjs` tester formel, enheder, reference, versionslager, numerisk output, signatur, rolleudfald og filteraggregation ved 1440 og 390 px. Angiv `LAB_BUILDER_FILES` med `private.pem`, `public.pem` og signeret GW7-styrke-0-score i `role-0/signed-scores.json`. Med `LAB_BUILDER_EXECUTE=1`, `LAB_RUNTIME` og `LAB_PYTHON` eksekverer testen den browserhentede TS-anmodning. For den publicerede adresse bruges `LAB_OS_TLS=1` og den eksisterende netværkskontrol.

A1–A5 samt A9–A12 i det fælles handoff afprøves inden for P3’s operatordomæne. Batchforsøg, forskningslog for forsøg og faktoriel analyse fra A6–A8 er afgrænset til P4/P5. [Acceptkriterier](https://github.com/pdamkier-del/fpl-analytics-app/blob/b1358f86e1f2d44363dd9cf0e2ed2874d71c5142/docs/model-lab/P4_P5_ACCEPTANCE_HANDOFF.md)
