# Experiment Lab og forskningslog

Experiment Lab bygger på [PR #85](https://github.com/pdamkier-del/fpl-analytics-app/pull/85), commit `33b09f3c1c68239fb404627a0d04ad287a9bc2ac`. De eksisterende Workspace-, Builder- og Historical Engine-runtimes leverer beregningerne. [Experiment Lab](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/experiments/)

| Arbejdsgang | I browseren | Lokal Python |
| --- | --- | --- |
| Nyt forsøg | Vælg oktober-B eller TS v3 som fast reference, vælg datagrundlag, mål, værdier eller interval og workerbudget. Overfør en funktion og dens parametre fra Builder. Hent et versioneret forsøgsforslag. | Bind forslaget til verificerede input og skriv manifest og planlagte forsøg før workerstart. Genbrug de godkendte operatorer og op til 12 konfigurationer inklusive reference. |
| MM-analyse | Se alle seks arkiverede arme. Filtrér på origin, spiller, klub, position og rolle. Vælg score, se fælles N, individuel N, dækningsgrænser, parameterkurver og ablation. | Genberegn og score nye styrker på verificerede GW6–8-origins. Udfald kommer fra den frosne officielle scorer. |
| TS-analyse | Sammenlign de seks publicerede planers vægte, køb/salg, opstilling, bank, hits, FT, trup og forventede point. Vis beslutningsstabilitet mellem naboværdier. | Afvikl nye godkendte funktioner med én dispatcher. Behold scenarier, syntetisk tilstand, kandidatgenerering og undiskonteret hitpolitik. |
| Forskningslog | Åbn publicerede forsøg, se alle statusovergange, hent manifest/forslag, importér signerede lokalkørsler og gem forskningsnoter i den valgte browser. | Behold immutable manifest-, event- og resultatfiler. Hent signeret eksport igen eller reproducer med samme forslag og kilder. |

Filen med forsøgsresultater signeres med samme Ed25519-mekanisme som Workspace. Browseren verificerer den valgte nøgle og kontrollerer manifestets bytehash, eventkæden, model og arkiv. Den bruger officielle udfald fra Historical Engine og afstemmer MM-scorer igen. Lokale signerede filer og konklusioner gemmes i IndexedDB i den samme browser. Systemet bruger lokal filbaseret opbevaring under det eksisterende `model_lab`-track. `registry/store.py` er gennemgået. Dets PostgreSQL-flow forventer autentificerede ejer- og kompositionsreferencer. Offlineleverancen kræver ingen database, nyt skema eller service.

## Verificeret MM-eksperiment

Manifestsum `fd09118ede0b4f4b848ed2813b7a384dd0664767a91073abb0a076344d59c5ed`. Den originale oktober-runtime `0b9a8543` bruger GW6–8, samme cutoff, 400 fælles scenarietræk pr. kamp i hver arm, samme frosne roster og samme endelige udfaldsrevision `b239c62613da3c3ea7131fdca15b829fa571ea9af28fc85db23e4dc8a4d8595c`. Der er 667, 667 og 668 fælles rækker pr. GW. Historiske akser som klub og rolle tages ved den oprindelige origin. [Kørsler og rækkeprognoser](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/experiments/mm.json)

| Styrke | Brier start | Log-loss start | Gns. P(0 min) | Brier 0 min | Log-loss 0 min |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0,00 | 0,081889 | 0,269740 | 0,585623 | 0,105206 | 0,386746 |
| 0,25 | 0,081824 | 0,269734 | 0,585457 | 0,105216 | 0,386792 |
| 0,50 reference | 0,081515 | 0,269315 | 0,585336 | 0,105178 | 0,387510 |
| 0,75 | 0,081170 | 0,269104 | 0,585235 | 0,105138 | 0,389510 |
| 1,00 | 0,081228 | 0,270285 | 0,585153 | 0,105157 | 0,392783 |
| Rolletildeling deaktiveret | 0,081889 | 0,269739 | 0,585578 | 0,105206 | 0,386792 |

| Styrke | Minut-MAE | Minut-RMSE | Minutbias | xP-MAE | xP-RMSE | xP-bias |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,00 | 12,07007 | 21,77849 | +0,23850 | 1,10976 | 2,03499 | +0,00799 |
| 0,25 | 12,07525 | 21,76783 | +0,23850 | 1,10619 | 2,02836 | +0,00728 |
| 0,50 reference | 11,96459 | 21,72686 | +0,23850 | 1,10683 | 2,02848 | +0,00817 |
| 0,75 | 11,78805 | 21,67856 | +0,23850 | 1,10194 | 2,02389 | +0,00985 |
| 1,00 | 11,60131 | 21,65801 | +0,23850 | 1,10026 | 2,02712 | +0,00407 |
| Rolletildeling deaktiveret | 12,07522 | 21,78197 | +0,23850 | 1,10824 | 2,03129 | +0,00683 |

Styrke 0,50 og den deaktiverede arm genbrugte P2-referencekørslerne. Styrke 0,75 genbrugte P3's tre kontrollerede replays. Styrke 0 genbrugte GW7. Otte manglende arm–origin-kørsler blev udført for 0, 0,25 og 1,00. Nye workers tog 21,5–44,2 s pr. origin. Arkiverne blev aflæst igen ved scoring. Aktiv 0 og deaktiveret rolletildeling gav forskellige scenariechecksums i alle tre origins. Deres næsten ens start-Brier maskerer forskelle i minutter og point.

Scorekurverne bruger samme skæringsmængde for alle planlagte arme. Den nye parrekontrakt `fpl.model-lab.paired-retrospective/1.0` binder kildetype, split, origin, ledeperiode, cutoff, modelinput, spiller–kamp, kohorte, mål og udfaldsrevision. `pair_losses` beholder sin tidligere standardkontrakt. Mikro vægter rækker ens, makro vægter origin-scorer ens. Makro-RMSE er middelværdien af de enkelte origin-RMSE. Bias er prognose minus udfald. Grafiske sekantstigninger beskriver de afprøvede mellemrum. Fysiske minutforventninger sammenholdes med officielle FPL-minutter.

Resultaterne er eksplorative. Blandt andet forbedres minut-MAE ved 1,00, mens start-log-loss og nulminutters-log-loss forværres i forhold til 0,50. Parret usikkerhed bruger fælles kronologiske originblokke for alle arme. Den afprøvede kontrakt kræver mindst `max(12, 4 × bloklængde)` origins og minimal dækning i hver origin. De tre oktoberorigins giver ingen intervaller. Stikprøven identificerer ikke en bekræftet vinder. Faktorielle kontraster og kontrol af 2×2-konfigurationer er testet med eksplicit syntetiske scorer. Reel faktoriel historisk beregning afventer en godkendt operator med kombinerede ændringer. En senere bekræftende undersøgelse kræver nye tidsfremadrettede data og på forhånd fastlagte multiplicitetstests.

## Verificeret TS-eksperiment

Manifestsum `a74e0789108ca2a0ce05facdb9a61a3a683079a726b493741c0710b2ccbeafcc`. De seks arme brugte `builder.py::run` med én `WorkspaceRunner`, samme chipsfri syntetiske starttrup, originalt forecast, 400 scenarier og shortlistens frosne 0,60-suffikser. Både .60 og .90 havde fuld outputparitet med Builder. [Kørsler, stier og ressourcekvittering](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/experiments/ts.json)

| Funktion | Transfers | Hitpoint | Usikkerhedsstraf | Samme handlinger som reference | Ændrede GW |
| --- | ---: | ---: | ---: | ---: | --- |
| ρ = 0,40 | 10 | 20 | 5 | 1 / 6 | 14–18 |
| ρ = 0,60 | 13 | 32 | 8 | 6 / 6 | Ingen |
| ρ = 0,75 | 13 | 32 | 8 | 6 / 6 | Ingen |
| ρ = 0,90 | 14 | 36 | 9 | 2 / 6 | 15–18 |
| ρ = 1,00 | 14 | 36 | 9 | 2 / 6 | 15–18 |
| To eksponentialfunktioner | 13 | 32 | 8 | 6 / 6 | Ingen |

Den syntetiske første handling er fælles. De senere økonomiske og sportslige følger er scenariebaserede forslag. Fuld historisk TS-afregning kræver de manglende sammenhængende originaler og armtilstande fra Historical Engine. Målfunktioner med forskellige vægte har forskellige skalaer. Rapporten opgør transferrespons, forventet xP pr. GW og omkostninger.

Kampworkeren kørte én gang, ugeartefaktet blev genbrugt og TS-workeren kørte seks gange. Den samme 0,60-reference gik fra 51,22 s kold til 1,235 s varm i samme dispatcher. Alle artefakter og numeriske output matchede. De øvrige konfigurationer tog 15,3–20,0 s hver med genbrug af kamp og uge. Maksimal registreret RSS for underprocesserne var ca. 383 MiB. Der var samtidig anden lokal testaktivitet. Runtime var Python 3.12.14, NumPy 2.3.5, pandas 2.2.3 og SciPy 1.17.0 på Linux x86_64.

Den separate ρ = 1,05-kontrol blev gemt med én gennemført reference og én afvisning før workerstart. Loggen har planlagt, kørende og afsluttet status, og testene genåbner afbrudte, afviste, fejlede, tidsbegrænsede og ikke-kørte forsøg. Genforsøg tilføjer hændelser. Tidligere observationer og resultater beholdes under deres oprindelige hashes. [Afvist kontrol og disposition](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/experiments/?study=invalid)

## Reproduktion

Brug de kontrollerede worktrees, kapsler og eksisterende afhængigheder fra [Mathematical Builder](MATHEMATICAL_BUILDER.md) og [Historical Engine](HISTORICAL_ENGINE.md). Browserens **Hent forsøgsforslag** kan bruges uden ny Python-kode. Følgende eksempel bruger en TS-funktion fra Builder.

```sh
python -m model_lab.experiments.run --proposal "$LAB_TMP/experiment-proposal.json" \
  --paths "$LAB_TMP/paths.json" --out "$LAB_TMP/experiment" --prepare-only
python -m model_lab.experiments.run --proposal "$LAB_TMP/experiment-proposal.json" \
  --paths "$LAB_TMP/paths.json" --out "$LAB_TMP/experiment"
python -m model_lab.experiments.report --run "$LAB_TMP/experiment" \
  --signing-key "$LAB_TMP/local-private.pem" --out "$LAB_TMP/experiment-signed.json"
```

For den publicerede TS-serie bruges `--preset ts`. Kontrolforsøget bruger `--preset invalid`. For MM bruges `--preset mm` samt `--runtime "$HIST_RUNTIME" --capsules "$LAB_TMP/capsules" --references "$LAB_TMP/replay" --history "$LAB_TMP/projection/scores.json"`. Gentagen `--role-cache` kan pege på tidligere verificerede P3-resultater. MM-eksport skal også have `--history "$LAB_TMP/projection/scores.json"`. Brug `--retry` for afsluttede fejl i samme manifest. Ændrede input eller indstillinger kræver en ny logmappe. Tidsbudgettet gælder hvert workertrin. Ed25519 bruges som i Builder-runbooken. Vælg offentlig nøgle og signeret log under **Gem en signeret lokal kørsel**. Forsøg og manuelle konklusioner kan genåbnes efter reload.

De tre mapper `mm`, `ts` og `invalid` samles i én rod til `model_lab.site.export_data --experiments <rod>`. Eksporten afstemmer resultater med de kendte Builder-kørsler og historiske arkiver, udelader rå brugerdata og gennemgår det eksisterende Pages-overlay. Builder kan gendannes med den tidligere `app/model-lab/` fra assetcommit `a5432cb2e415a2cec484c1853f8f0302f3fed18a` og Pages-input `07c8600b69deab098737947bb10165cd2f146f38` gennem samme checksumgates.

## Acceptmatrix til næste levering

| Gate | Afprøvet | Resterende afgrænsning |
| --- | --- | --- |
| A1 | Library → Builder → ændring, uafhængig lagring og reset. Nyt forsøg viser ingen resultater fra det forrige. | Frossen reference for hver af de to godkendte bindings. |
| A2 | Matematiske domæner, enheder, afhængigheder og versioner. ρ = 1,05 afvist i faktisk runner. | Samme afgrænsede sprog som Builder. |
| A3 | Faktiske chipfri planer med vægtgrid og browseroverført blanding. Eksakt .60/.90 og fælles shortlist. | Arkiveret seks-GW-respons. |
| A4 | Otte nye MM arm–origin-kørsler samt paritet og verificeret cachegenbrug. | Rolletildelingen er det godkendte historiske udskiftningspunkt. |
| A5 | 2.002 fælles officielle udfald. Uafhængige Brier/log-loss-kontroller for alle, Raya, Arsenal og GW-udsnit. | Oktoberreplay er udviklingsdata. |
| A6 | To faktiske batches og separat afvisning. Budget, kilder, udfald og alle konfigurationer står i manifestet før workerstart. | Højst 12 konfigurationer pr. forsøg. |
| A7 | Append-only lokal log, genlæsning, nyt forsøg, signatur og ændret manifest afvist, manuel konklusion efter reload. | Lokal fil og IndexedDB. Intet serverregister aktiveret. |
| A8 | Faktisk ablation, følsomhed og dækningsgates. 2×2-kontrakt og parret bootstrap afprøvet på erklærede syntetiske inputs. | Tre origins giver ingen intervalestimering. Kombineret historisk operator mangler. |
| A9 | Én fælles MM/PM-beregning, varm reference og filter uden worker eller netværksanmodning. | Genbrug er bundet til identiske input, runtime og valg. |
| A10 | Chromium på 1440 og 390 px med navigation, import, afvisning og reload. | Nye tunge kørsler foregår i brugerens lokale runtime. |
| A11 | Pages-overlay, seks produktionstjek, uafhængig readback og frosne protokoller. | Ingen privat ejeradgang i denne levering. |
| A12 | Eksakte kilder, versioner, reproduktionskommando og tidligere assetversion. | Vægte og cache er målt på den anvendte Linux-runtime. |

Testforløbene ligger i `model_lab/site/test_experiments.py` og `test_experiments.cjs`. Det fælles handoff og dets referenceimplementeringer er indlæst fra `b1358f86`. Handoffets sammenligning, følsomhed, ablation og bootstrap er tilpasset de faktiske signerede P4-artefakter. [Acceptmatrix og testgrundlag](https://github.com/pdamkier-del/fpl-analytics-app/blob/b1358f86e1f2d44363dd9cf0e2ed2874d71c5142/docs/model-lab/P4_P5_ACCEPTANCE_HANDOFF.md)
