# Historical Engine

Historical Engine udvider den eksisterende evaluering fra PR #83 (`f99da30d1148b4f7ec9a15b39a185ff80b1a5189`). Vælg **Retrospektiv sammenligning · GW6–8** under **Prognoseserie**. Begge B-konfigurationer bruger samme oktoberkapsel pr. origin, samme spiller–kamp-kohorte og samme endelige FPL-udfald. Grafer og scores opdateres med spiller-, klub-, positions-, rolle-, periode- og originfiltrene. Reference og alternativ vises på samme akse. [Historisk evaluering](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/evaluation/)

## Genberegning og versioner

Referencekørslen bruger oktober-B med fælles rolletildeling ved arkivets styrke 0,5. Den alternative kørsel bruger den eksisterende kontrolarm fra `run_joint_gk_preview.current`, hvor argumenterne `assignment_history` og `assignment_strength` udelades. De to arme bruger identiske inputfiler, GK-politik, mål- og straffeparametre, officiel scoring, 400 træk og kampens seed-offset fra seksugerskalenderen. RNG og fælles træk bevares inden for hver arm. Sammenligningen af statistik er parret på observerede spiller–kamp-rækker. Trækordenen på tværs af armene bruges ikke til scenarieparring. [Versionsstyret rollepolitik](https://github.com/pdamkier-del/fpl-analytics-app/blob/03d5c4d4777b44bc1d37884a1cf4dde106b45cab/analysis/results/joint-role-candidate-20261022/policy.json)

Replayen bruger arkivets numeriske kilde `03d5c4d4777b44bc1d37884a1cf4dde106b45cab` gennem den publicerede oktober-runtime `0b9a85436a6e4d89e757afa6431bb576d90b4b22`. Novemberreferencen i Workspace har sin egen inputkontrakt og sin egen reference. Backtestscriptet køres i en isoleret proces med de samme numeriske miljøkontroller. Adaptoren fastholder det arkiverede backtestscript og opsamler de faktiske scenarier fra dets eksisterende kampoperator. [Replay-adapter](../../model_lab/engine/historical.py) · [Oktoberarkiv](https://github.com/pdamkier-del/fpl-analytics-app/tree/0b9a85436a6e4d89e757afa6431bb576d90b4b22/analysis/results/current-season-b-backtest-20261027)

| Origin | Input-cutoff (UTC) | Kilde | Referenceparitet | Rækker |
| --- | --- | --- | --- | ---: |
| GW6 | 10. okt. 07:35:11,016234 | Originale Core-, live-input- og simulatorcheckpoints | Eksakte skalarer og kampaudit | 667 |
| GW7 | 17. okt. 06:55:48,510321 | `diagnostic-39011647304-1` | Eksakte skalarer og kampaudit | 667 |
| GW8 | 23. okt. 13:24:39,808334 | `diagnostic-39960797508-1` | Eksakte skalarer og kampaudit | 668 |

Alle syv beregningsinput og fem målmodelkilder pr. origin matcher den arkiverede byteidentitet. GW7 og GW8 bindes desuden til ZIP-checksum og medlemschecksums. Det oprindelige kildemanifest og dets optagelsesklokkeslæt bevares. Beregningskvitteringerne indeholder begge konfigurations- og outputchecksums, arkivinput, modelkode, den gamle export-roundoff og de genberegnede vektorchecksums. I GW6 reparerede den historiske eksport 58 `p_play`-værdier ved grænsen (maks. 1,5543 × 10⁻¹⁵). Sammenligningen med det publicerede arkiv gav præcis lighed. Vektorerne er genberegnede. Det oprindelige oktoberarkiv indeholder kun skalarerne og kampauditen. [Publicerede replaykvitteringer](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/workspace/replay-scores.json)

Den permanente 2024/25-kapsel, Core-databasen og PR4-kapslen blev gendannet med eksisterende checksumscripts. Rolletræningen genopbyggede 50.231 rækker og 57.030 verificerede spillerobservationer. De to retrospektive PR4-kontroludsnit havde maksafvigelser 2,90 × 10⁻¹⁰ og 3,40 × 10⁻¹⁰. PR9-featuregaten gav præcis lighed. SQLite-læseren bruger read-only-tilstand, og replayen kontrollerer delte inputbytes igen efter begge arme.

En ny gendannelse fra de oprindelige release-ZIP'er reproducerede alle de forventede inputchecksums for GW7 og GW8. For GW6 afveg en ren gendannelse i én af de syv beregningsfiler. `target.csv.gz` havde forskelle i historikfelter som `stable_p`, `history_n` og `last_started`, og den afledte fortidige rolletabel havde også en anden checksum. De to autentiske filer fra den bevarede GW6-kapsel er derfor publiceret separat med de forventede arkivchecksums. Begge indeholder offentlige spillerfeatures. Targetfilen har ingen udfaldsfelter, og rolletabellens kendthed ligger før cutoff. [GW6-target](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/workspace/gw6-recovery/target.csv.gz) · [GW6-rolleinput](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/workspace/gw6-recovery/reconstructed_training_features.csv.gz)

## Scores mod endelige FPL-udfald

Alle 2.002 rækker i de tre udviklingsorigins har en fælles officiel label. Grundlaget er den checksummede `backtest-outcomes.json` fra den ugentlige rapport. `b239c62613da3c3ea7131fdca15b829fa571ea9af28fc85db23e4dc8a4d8595c` identificerer udfaldsrevisionen. Brier og log-loss beregnes med PR #83's eksisterende scorer, herunder log-loss-afgrænsning 10⁻⁶. RMSE er kvadratroden af den gennemsnitlige kvadrerede fejl i hver arm. De historisk rekonstruerede roller og +3/+4 timers kendthedsproxyer begrænser evidensen til udviklingsdiagnostik. [Verificeret udfaldsrevision](https://github.com/pdamkier-del/fpl-analytics-app/blob/bd605c60bf35f0b39c1ceb1ac85561b5869fd1de/app/mm-preview/weekly-review/backtest-outcomes.json)

| Startchance | Fælles N | Brier med / uden fælles roller | Log-loss med / uden fælles roller |
| --- | ---: | ---: | ---: |
| GW6 | 667 | 0,073663 / 0,074357 | 0,261380 / 0,263269 |
| GW7 | 667 | 0,081397 / 0,081861 | 0,266256 / 0,266907 |
| GW8 | 668 | 0,089473 / 0,089437 | 0,280293 / 0,279029 |
| Samlet | 2.002 | 0,081515 / 0,081889 | 0,269315 / 0,269739 |
| Arsenal | 87 | 0,123747 / 0,125307 | 0,364686 / 0,367983 |

Samlet officiel minut-MAE er 11,96459 / 12,07522, og xP-MAE er 1,10683 / 1,10824. Startchancen ændredes i 1.309 rækker og xP i 1.460. For Raya har begge arme samme startscore på tre rækker. Ved manglende arm eller label angiver visningen fælles N og antal med hver forudsigelse. Filtervalg bruger indlæste værdier uden replay. De alternative og frosne indikatorer kombineres kun ved samme origin, cutoff, målenhed, spiller, kamp, labelrevision og frosne kohorte.

## Originaler og TS-dækning

PR #83's GW8–11-scores bevarer deres 2.679 rækker fra originale før-deadline-prognoser. Dækningsmatricen tilføjer originalerne GW12 og GW13 med verificeret forecast, officielle priser, trup, kampprogram og 400 træk pr. spilleruge. Udvælgelsen bruger den ugentlige rapports seneste berettigede før-deadline-commit pr. origin. GW12 og GW13 står som afventende i udfaldsrevisionen fra 30. november. De oprindelige og retrospektive GW8-rækker vises under deres respektive prognoseserier. Den præregistrerede GW12–27-evaluering anvender fortsat sin egen udvælgelse og protokol. Releaseinventaret indeholdt otte GW12- og ti GW13-prognoserevisioner ved kontrollen. [Dækningsmatrix](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/archive/workspace/coverage.json)

| Kilde | Verificeret til planlægning | Hvad der mangler til fuld historisk TS-afregning |
| --- | --- | --- |
| Originale B-origins GW8–13 | 36 af 36 origin–mål-GW-par med afstemte kampe, spillere, priser, trupper og vektorer | Verificerede starttilstande og kronologiske armtilstande med køb, salg, FT, bank og udfald gennem hele perioden. Derudover kræves versionskompatibel TS-afregning for hver historisk B-udgave. |
| Oktoberreplay GW6–8 | Priser, trupper og tidsplan ved cutoff. Forecast og 400 træk til origin-GW i 3 af 18 par. | Forecast og scenarier til de 15 fremtidige origin–mål-GW-par. Et senere forecast kan ikke erstatte det manglende tidligere origin. |
| GW1–5 | Verificerede registreringssnapshots findes. | Uændret målmandsmodel kræver fem tidligere ligakampe pr. hold. En godkendt sæsonstartspolitik og egne originprognoser mangler. |
| 2025/26-v4 | Den eksisterende dækningsaudit blev genkørt. 17 af 213 nødvendige par ligger på diagonalen GW22–38. | 196 par, tidligere officielle priser, 32 trupidentiteter på 26 kampe samt præ-deadline fremtidig BGW/DGW-plan, BPS og komplet afregningskobling. |

Den tidligere TS v3-kørsel har rekonstrueret beslutningstilstand og Phase5Q-proxy i dele af horisonten. De tidligere enkeltorigin-tests med komplette forecastvinduer giver en fungerende plan fra en syntetisk tilstand. En rullende seks-GW-evaluering med officielle point er fortsat blokeret. TC's originale full-half-træk mangler fortsat. [Eksisterende 2025/26-audit](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/scripts/audit_season_replay_coverage.py)

## Lokal reproduktion

Brug Python 3.12 i den numeriske fils pakkemiljø. Opret `$HIST_RUNTIME` som et isoleret worktree ved `0b9a85436a6e4d89e757afa6431bb576d90b4b22`. Kør bootstrapkommandoerne i det worktree.

```sh
export PYTHONPATH=src:scripts:analysis
python scripts/restore_core_checkpoint.py --out work/core.sqlite3
python scripts/archive_role_injury_mm.py --restore work/mm-integration-source
python scripts/restore_2024_25_data_checkpoint.py
python scripts/locked_numerical_runtime.py scripts/prepare_mm_role_training.py
python scripts/locked_numerical_runtime.py scripts/validate_current_b_features.py
```

Brug `scripts/prepare_season_backtest_capsule.py` til fremstilling af `$LAB_TMP/capsules/gw6`, `gw7` og `gw8`, hver med `source/` og `inputs/`. De permanente release-manifester for GW7 og GW8 ligger under oktoberarkivet. Anbring hvert med den tilsvarende `diagnostic-snapshot.zip` under samme filnavnestamme. Hver GW7–8-kapsel skal have den checksummede ZIP tilgængelig som `release.zip`. Til GW6 læser den oprindelige preparer tidlige registreringssnapshots og det rekonstruerede rolleinput fra `work/live-final-model/predeadline_2026_archives/` og `data_v1_1/derived/live_locked_inputs/2026-27-v1/reconstructed_training_features.csv.gz`. Begge findes i GW7-releasen. Prepareren filtrerer dem på GW6's kamp- og kendthedsnøgler. Brug det foregående origins `inputs/role-ledger.csv.gz` som `--ledger` for GW7 og GW8. Kør i rækkefølge GW6 → GW7 → GW8. [Oktoberarkivets runbook](https://github.com/pdamkier-del/fpl-analytics-app/blob/0b9a85436a6e4d89e757afa6431bb576d90b4b22/analysis/results/current-season-b-backtest-20261027/README.md)

Når GW6 er klargjort, skal de to filer fra `gw6-recovery/` indsættes som `gw6/inputs/target.csv.gz` og `gw6/source/data_v1_1/derived/live_locked_inputs/2026-27-v1/reconstructed_training_features.csv.gz` i den isolerede kapsel. SHA-256 skal være henholdsvis `6fd9601f80a6a9ad38c686a70ffdea60ca666637b97e2bb6c799462eea9e1f78` og `c8fa7d0db1d687d950ac484dbaa3e8872b7c85bcd00c86d40ae57e34e8083e4a`. Replayen kontrollerer begge værdier automatisk.

Brug `python scripts/locked_numerical_runtime.py scripts/audit_season_replay_coverage.py --out "$LAB_TMP/legacy"` fra `161b67b6` til at genberegne den ældre dækningsaudit. Kør derefter disse kommandoer fra Historical Engine-branchen, hvor Git-objekterne fra oktoberarkivet, den ugentlige rapport og estimatorevidensen er tilgængelige.

```sh
python -m model_lab.engine.historical --runtime "$HIST_RUNTIME" --capsules "$LAB_TMP/capsules" --out "$LAB_TMP/replay"
python -m model_lab.site.historical_scores --runtime "$HIST_RUNTIME" --capsules "$LAB_TMP/capsules" \
  --replays "$LAB_TMP/replay" --legacy "$LAB_TMP/legacy/manifest.json" --out "$LAB_TMP/projection"
```

Replaymappen indeholder en kvittering, en tidsmåling og de 400 minut- og pointtræk pr. spiller–kamp i `scenarios.json.gz` for hver arm. `--gw 7` afgrænser eksekveringen til en enkelt origin. Webbuildet bruger `python -m model_lab.site.export_data` fra Workspace-runbooken med `--historical-replay "$LAB_TMP/projection"`. Browsere kan filtrere publicerede scorerækker direkte. Nye numeriske kørsler foregår i den lokale reference-runtime. Til signeret import bruges `historical_scores` med `--gw 7 --signing-key <lokal-Ed25519-nøgle>` og den tilhørende offentlige nøgle. Siden accepterer gentagelser, hvis alle scorerækker og kvitteringer matcher de publicerede data. [Eksisterende statisk build og signering](WORKSPACE.md)

## Verificeret leverance

| Krav | Status | Evidens |
| --- | --- | --- |
| P2.1–2.2 · Kilder og originaler | Bestået | Ni origins i dækningsmatricen, 54 mål-GW-celler og ny eksport af GW8–11 byteidentisk med PR #83. To verificerede originalorigins afventer udfald. |
| P2.3 · Replayparitet | Bestået | 667 + 667 + 668 eksakte skalarrækker. Kampaudit matcher arkivet, og genberegnede scenarier er bundet af checksums. Begge arme i frisk gendannet GW6 gav samme forecast-, audit- og scenariebytes som de første kørsler. Den enkelte genkørsel målte 32,0 s for reference og 18,6 s for den alternative arm. |
| P2.4 · Reel historisk sammenligning | Bestået | Begge rollevarianter eksekveret på samme verifikationskæde. Den publicerede visning er afstemt mod Brier, log-loss og xP-fejl beregnet uafhængigt pr. spiller–kamp. |
| P2.5 · Seks-GW TS | Audit bestået, fuld afregning blokeret | 36 af 36 originale forecastceller, 3 af 18 oktoberreplayceller og den genkørte 2025/26-matrice. Manglende sampler og armtilstande er dokumenteret. |
| P2.6 · Eksisterende Model Lab | Bestået | Historiske filtre, begge kurver og signeret GW7-import på publicerede bytes i Chromium ved 1440 og 390 px. Workspace og Explorer bestod på de samme bredder. |

`model_lab/site/test_historical.py` kontrollerer replaykvitteringer, de fælles kohorter og den matematiske afgrænsning for BGW/DGW. `model_lab/site/test_historical.cjs` tester den faktiske evaluering for alle spillere, Raya, Arsenal og et sammensat filter samt RMSE og import. De eksisterende `test.cjs`, `test_workspace.cjs` og fase 1C-tests er genkørt. I alt bestod 41 pytest-kontroller og de ni selvstændige matematiktests fra handoffet. To PostgreSQL-regressioner kræver disponibel testdatabase. Udvidelsen bruger det eksisterende GitHub Pages-workflow og den uafhængige readback matchede 28 Lab-filer og seks produktionschecksums. [Pages-kørsel](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46509839470)
