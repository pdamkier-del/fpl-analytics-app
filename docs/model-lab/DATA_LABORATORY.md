# Data Laboratory og Minimal MM

Forskningsleverance oven på PR #90. Åbn Model Lab-preview, vælg **MM → Statistisk kvalitet → Åbn Data Laboratory og Minimal MM**. Den eksisterende reference, de signerede operatorkørsler og den almindelige FPL-publicering har hver deres afgrænsede rolle.

## Datagrundlag og brugsret

| Sæson | Slutobservationer | Spillere | Kampe | Adgang |
|---|---:|---:|---:|---|
| 2022/23 | 26.505 | 778 | 380 | Verificeret Core-kapsel, lokal import |
| 2023/24 | 29.725 | 865 | 380 | Verificeret Core-kapsel, lokal import |
| 2024/25 | 27.283 | 784 | 380 | Verificeret Core-kapsel, lokal import |
| 2025/26 | 29.747 | 841 | 380 | Verificeret Core-kapsel, lokal import |
| 2026/27 | 7.506 | 674 | 114 | Genbrug af de eksisterende publicerede spiller- og prognosearkiver |

Core-kapslens 113.260 rækker indeholder slutobservationer med unikke nøgler på sæson–kamp–spiller-UUID. Kapslens registrerede høsttid er 20. september 2026. Vi bruger de oprindelige timestamps som proveniens. Historiske MM-A–D-kørsler bruger en særskilt kendthedsproxy på mindst kickoff plus 24 timer og et GW-cutoff udledt af første arkiverede kickoff minus 90 minutter, hvor et originalt cutoff mangler. I 2026/27 bevares de eksakte arkiverede forecast-cutoffs ved matchende origins. Original B-score kræver eksakt spiller–kamp-identitet, matchende officielle start-/minutlabel og samme forecast-cutoff. FPL-position i det nuværende publicerede spillerarkiv er en senere klassificering til populationsfilter. Modelhistorik starter forfra ved sæsonskift. Registeret fastholder forskellen mellem en mapning via UUID og dokumentation for en bestemt klubs registrering på en bestemt dato.

- **2024/25 formation og roller.** De 1.599 filer fra sæsonkapslen bestod checksumkontrol. 10.703 rå rolleinput dækker flere turneringer. 8.360 PL-formationer kunne matches til kamp og spiller. Ingen af de matchede rækker havde en verificeret `final_role`. Den publicerede 2026/27-kilde har 2.508 matchende rækker med særskilt rolle- og formationsinformation. Kildebelastning for pokal og Europa findes delvist. En konsistent spiller-til-kamp-eksponering på tværs af turneringer og landshold er åben.
- **Tilgængelighed.** Den eksisterende audit registrerede 59.294 rå 2025/26-poster. Den verificerede eksport har 28.960 strenge spiller–GW-poster fra GW2–38 samt 23.973 fra 2024/25. Joinet pr. kamp med deduplikering og krav om kildetid strengt før valgt cutoff giver henholdsvis 28.959 og 23.976 rækker. Double gameweeks kan give flere kampjoin end spiller–GW-poster. Alder kan knyttes til 4.863 rækker fra 2024/25 og 11.550 fra 2025/26. Medicinske start- og slutdatoer, tilbagevenden, spillerregistrering, udskiftningens klokketid, præcis historisk hvileeksponering, karantæner og trænerskift er ufuldstændigt dækket. Matrixen viser ukendt ved manglende evidens.
- **Vaastav.** Den fastlåste oversigt har mapper 2016/17–2026/27. Den kontrollerede GW1 2016/17 CSV har 524 rækker med minutter, runde, kickoff og spiller-id. Originale kildetimestamps og startlabels fremgår ikke af filen. Repositoriets MIT-licens dækker koden og angiver FPL og Understat som ejere af data. Rå sæsonfiler er ikke redistribueret og indgår ikke i træning her. 2016/17–2021/22 har alene registreret kildebevis og kræver dokumenterede datarettigheder samt selvstændig tids-/identitetsvalidering før integration. [Kilde ved kontrolleret commit](https://github.com/vaastav/Fantasy-Premier-League/tree/7ca01d3821a68ced454cd1f2195be40ed697629b)
- **withqwerty.** Premier League-mapperne spænder fra `2015` til `2025`. Den kontrollerede Bournemouth-JSON for 2015 har tre turneringer og et overordnet `scrapedAt`-felt. Kilden beskriver et ugentligt Transfermarkt-scrape og retrospektive fraværsgrunde. `scrapedAt` alene beviser ikke, hvornår en skadeårsag blev kendt. Der blev ikke fundet en offentlig licens til at rehoste råmaterialet. Data er kun inspiceret som kildestikprøve. [Kilde ved kontrolleret commit](https://github.com/withqwerty/availability-data/tree/5c6286c24dd58b3c9a6b4f5ccbd0c6e6466cb7dd)
- **Injury and Illness Surveillance Programme.** Publikationen rapporterer 24,9 skader pr. 1.000 kamptimer (95 % CI 24,0–25,8) og 3,6 pr. 1.000 træningstimer (3,3–3,8). Generatorens illustrative udgangspunkt er 20 og 3 pr. 1.000 eksponeringstimer med særskilte stressmultiplikatorer. Det er scenarieinput, uden individuel hazardkalibrering eller dokumenteret skadesvarighed pr. spiller. [Studie](https://pmc.ncbi.nlm.nih.gov/articles/PMC13633597/)

Registeret og eksportrapporten fastholder version, datoperiode, enheder, antal kendte værdier, kilde- og rå-/afledte filhashes, kompatible modeller, tidligere anvendelse og klassifikationen observation, original forecast, retrospektiv konstruktion, estimat, syntetisk observation og skjult tilstand. På Pages ligger de aggregerede JSON-filer samt allerede publicerede 2026/27-data én gang. De fire Core-filer består af reproducerbare lokale projektioner. CSV-udtræk fra tredjepart er ikke en del af leverancen.

## Metode

MM-A bruger seneste kendte minutlabel. MM-B estimerer vægten mellem de seneste to kampe. MM-C bruger normaliserede vægte `ρ^j` over seneste først, herunder 0, finmasket nær 0 og 1. MM-D bruger `2^(-d/h)` med døgn siden seneste kendte kamp, inklusive grænserne lige vægt og vægt ved seneste tidspunkt. Historiske minutter må kun komme ind med `kendt < cutoff`. Hver række har fælles inputhistorik og udfald for A–D. Filtre og stikprøver udvælger målrækker. Kendt fortid bevares til historik, også når en tidligere kamp ligger uden for filteret. Identitetshashes omfatter valgte og scorede nøgler hver for sig.

En tidlig træningsperiode estimerer populationsfordeling og `P(start | minut)`. Vægte vælges på validerings-RMSE. En særskilt kalibreringsperiode estimerer shrink mod populationssandsynligheden via log-loss. Standardgrænserne er 24 %, 47 % og 61 % af unikke cutoffs. Labels til parameter-/kalibreringsfit skal være kendt før den efterfølgende periode. De fire komplette sæsoner har desuden et tidligere adskilt testvindue med genestimering ved dette tidligere origin. Den aktuelle delvise sæson har ét. Historiske resultater, inklusive de særskilte testvinduer, er udviklingsevidens med kendthedsproxy. Et prospektivt uafhængigt bevis kræver fremtidige GWs.

Scorer: MAE og RMSE i minutter, signeret bias, median-MAE, diskret CRPS, Brier og log-loss for start, positiv spilletid og 60+ samt kalibreringsbins. Parret Δ MAE bygger på 600 resamples af sammenhængende fire-GW-blokke inden for sæsonen, mindst otte GW-grupper. Sammenligningen med original B bruger eksakt fælles observationsmængde. Referencearkivet leverer ikke en fuld kompatibel minut-PMF til CRPS på den fælles mængde.

Generator G1–G6 har separate hierarkier og skadetilstande, hierarkisk konkurrence, rollebrud, kamp-/træningsskader ud fra eksponering, restitutionsforløb, kort/karantæne, kampbelastning og gyldige substitutioner. Start-XI følger formationskrav, 11 spillere er på banen i hele den fysiske kamp, maksimalt fem udskiftninger i tre vinduer. Tidsafhængig hazard anvender `1 − exp(−λΔt)` stykvis, med eksponering målt i timer. Nuller i observationer forbliver faktiske nuller. Højrecensurerede forløb tælles særskilt. Ingen uidentificerede historiske skadeforløb blev imputeret. De syntetiske holdoutregimer har seeds 200011–200016 og ændrede stressparametre. Historikvægtene er frosne fra en særskilt G6-kørsel ved seed 70378. Skjulte tilstande leveres aldrig til predictorens rækker.

## Hovedresultater

| Sæson | Fælles N | A RMSE | B RMSE | C RMSE | D RMSE |
|---|---:|---:|---:|---:|---:|
| 2022/23 | 12.020 | 26,05 | 24,57 | 23,62 | 23,94 |
| 2023/24 | 12.777 | 23,25 | 22,16 | 21,66 | 21,88 |
| 2024/25 | 11.590 | 25,70 | 24,28 | 23,13 | 23,18 |
| 2025/26 | 12.346 | 24,43 | 23,74 | 22,61 | 22,60 |
| 2026/27 | 2.949 | 24,80 | 23,77 | 23,42 | 23,92 |

På de fælles 2026/27-rækker fik den frosne reference RMSE 20,94 og MAE 11,72. MM-A ramte MAE 11,38 og MM-C 11,68. MM-A er en stærk enkel benchmark for absolut fejl. MM-C har lavere RMSE på forventede minutter og lavere CRPS end A. I 2024/25 er det parrede C-minus-A-estimat for MAE +0,826 min [0,595; 1,104]. 2026/27 har få test-GWs til det valgte bootstrap. Start-Brier/log-loss er 0,09689/0,32774 for A, 0,09396/0,31716 for C og 0,07433/0,24001 for den frosne reference. Den frosne reference har også lavest Brier og log-loss for positiv spilletid og 60+ minutter i det fælles sæt.

Udvidelser føjes til C én ad gangen som residualkorrektion med egen valideret vægt. Vi undersøgte seneste kendte startstatus, strikt tidsverificeret tilgængelighed, seneste kendte taktiske rolle og seneste kendte FPL-point på hver gruppes fælles rækker. Eksempelvis faldt 2025/26-RMSE fra 22,56 til 21,94 på 12.335 fælles rækker efter tilgængelighedsjustering. Ændringerne varierer mellem sæsoner. Historisk hvile, konkurrence og samlet belastning afventer en anvendelig tids- og dækningskontrakt. De komplette scores og syntetiske stressresultater findes i browserens detaljer og den checksumverificerede rapport.

Behold den frosne MM-reference. A er en punktbenchmark, C en enkel benchmark for forventning og fordeling. Ingen kandidat går videre til PM/TS-finalistberegning. MM-E og MM-F er udsat, som planlagt i briefen. Parameterkurver varierer én parameter med faste øvrige valg. Der er endnu ingen fælles interaktionsflade for flere ændrede parametre i Minimal MM.

## Brugerforløb og reproduktion

I browseren kan du beregne A–D på den nuværende sæson, generere G1–G6, importere en verificeret lokal projektion, filtrere, vælge seed og kronologiske perioder, fastlåse én historikparameter, læse kalibrering og hente en forsøgsrecept med alle valgte rækkenøgler. Forskningslogin gør det muligt at gemme versioner, filtre, parametre, seed, score, konklusion og identitetshashes i det eksisterende ejerisolerede Neon-register. Recepten gemmer rækkenøgler direkte ved højst 256 nøgler. Større udvalg kan genfindes deterministisk fra den versionsfastlåste kilde, filtre, seed og to identitetshashes, og rækkenøglerne kan hentes som fil. Data Lab og CLI bruger den samme JavaScript-beregningskode. Data Lab-resultater er mærket browserberegning. De eksisterende hosted, signerede MM/PM/TS- og forsøgsjobs bruger deres eksisterende kø og kontrakt. Tunge Data Lab-job i den signerede kø er en åben integrationsopgave. Den fælles hosting behøver ingen ændring for dette preview.

Gendan den fastlåste Core-kapsel via repositoryets `scripts/restore_core_checkpoint.py` og `model/checkpoints/phase5e_core/PARTS_MANIFEST.json` ved revision `161b67b6fb8786a38e78c245b92a03ad841575d8`. Brug derefter `scripts/restore_2024_25_data_checkpoint.py` og `scripts/archive_role_injury_mm.py --restore <mappe>` på de respektive kapsler `season_2024_25_v1` og `role_injury_mm_20261016`. De eksisterende scripts validerer dele, arkiver og medlemmer før eksporten. Den aktuelle `--public-archive` er den checksummede katalogprojektion, som allerede publiceres under `model-lab/archive`. Bevar kilderne lokalt med følgende kommandoer:

```sh
python -m model_lab.data_lab.export \
  --core "$lab_data/core.sqlite3" \
  --core-manifest "$source_checkout/model/checkpoints/phase5e_core/PARTS_MANIFEST.json" \
  --historical-2024 "$lab_data/2024-25/data_v1_1/derived/season_2024_25_v1" \
  --availability "$lab_data/role/results/source_backed_news.csv.gz" \
  --public-archive "$lab_data/public/archive" --out "$lab_data/data"
node model_lab/data_lab/run.cjs "$lab_data/data" "$lab_data/data/report.json"
node model_lab/site/test_data_lab.cjs --math-only
```

Byg det eksisterende preview med `LAB_DESIGN_PREVIEW=1` og `LAB_DATA_DIRECTORY` pegende på eksportmappen. Kør `LAB_URL=<preview-url> node model_lab/site/test_data_lab.cjs` med repositoryets Playwright-dependency. Testen beregner den originale references fælles rækker og et selvstændigt syntetisk scenarie i Chromium på 1440 og 390 px.

Det valgfrie `LAB_DATA_DIRECTORY` i browsertesten tilføjer kontrol af forkert filhash og genberegning fra 2024/25-filen. `LAB_QA_TOKENS_DIRECTORY` aktiverer Neon-testen med to autoriserede, midlertidige forskernøgler i filer med navnene `qa-a.token` og `qa-b.token`. Kør den mod den publicerede route. Testen opretter en syntetisk forskningspost for testejeren og genlæser den i en frisk mobilprofil. Den anden testejers visning kontrolleres særskilt.
