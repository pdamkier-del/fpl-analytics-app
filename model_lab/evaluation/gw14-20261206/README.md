# GW14-evaluering, 2026/27

**Foreløbige officielle udfald, 6. december 2026.** Samtlige ti kampe har foreløbige resultater. FPL har stadig `finished=false` og `data_checked=false` på GW14. De 679 officielle rækker summerer til 915 point. G. Pickford, Jones, Chambers og McDonnell har 0 minutter og 0 point og findes uden for den seneste frosne prognosepopulation. [FPL's kampe](https://fantasy.premierleague.com/api/fixtures/) · [FPL's rundeudfald](https://fantasy.premierleague.com/api/event/14/live/) · [Officiel status](https://fantasy.premierleague.com/api/bootstrap-static/)

## Originale prognoser

Den senest fundne gyldige original havde GW13 som origin og GW14 som lead 1. Den havde datacutoff 30. november kl. 22.46.21 dansk tid, `data_cutoff=2026-11-30T21:46:21.998838+00:00`, og publiceringskvittering kl. 23.16.39. GW14-fristen var 5. december kl. 12.00 dansk tid. Ingen gyldig GW14-origin-publicering blev fundet i releases, preview eller producentkørslerne. Den sidste planlagte kørsel før deadline 5. december stoppede ved kildekontrollen. Arkiverede lead 1-prognoser anvender 400 træk pr. kamp. Forecast, MM og manifest er verificeret mod SHA-256 i publiceringskvitteringen og forecast/MM også mod manifestet. [Seneste original](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-0b3f799bfb1eda89b0b18f49bf22507de4572200b562ce2bd2b23e06cdf85598) · [Kørsel før deadline](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/47495266626)

| Original | Rækker | MM MAE / RMSE | Start-Brier / log-loss | PM MAE / RMSE / CRPS | Sum xP | Faktisk |
|---|---:|---|---|---|---:|---:|
| 28/11, b5bac | 674 | 13,9480 / 24,2823 | 0,10247 / 0,31493 | 1,22278 / 2,20306 / 0,80567 | 923,8950 | 915 |
| 30/11, 0b3f7 | 675 | 12,5935 / 22,2959 | 0,08600 / 0,27073 | 1,19474 / 2,17886 / 0,78174 | 917,7075 | 915 |

Den efterfølgende 30/11-original forbedrer MM på samme 674 rækker (MAE 12,6094) og reducerer også PM's MAE og CRPS (1,19638 og 0,78290). Kontrolleret join er officielt FPL-element og kamp-id. CRPS er beregnet over de frosne heltalstræk. [Original 28/11](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164) · [Publicerede metrikker](metrics.json)

## Minutafvigelser, seneste original

| Spiller | Minutter forventet → faktisk | Klassifikation |
|---|---:|---|
| Tyrick Mitchell | 84,4 → 0 | Skadesnyt i FPL 3. december, efter prognosen, før GW14-fristen. |
| Oli McBurnie | 71,0 → 0 | Karantæne i GW14 efter arkivets informationsfrist. |
| Ousmane Diomande | 5,4 → 90 | Sandsynlig rolleændring. Startede også i GW13, efter at denne prognose var frosset. Øvre inklusiv hale 4,49 %. |
| Boubacar Kamara | 84,5 → 0 | Fravær efter knæproblemer i GW13. Han var meldt forventet klar fredag. Fraværets præcise årsag er uafklaret. |
| Nikola Milenković | 83,7 → 0 | Sygdom registreret i GW13 efter prognosens cutoff. Årsag til fortsat fravær i GW14 er uafklaret. |
| Pascal Struijk | 35,4 → 90 | Startede også i GW13. Rolle- og trupændring er plausibel, især med Dunk ude. |
| Lewis Dunk | 46,6 → 0 | Skade dateret før denne prognose. GW14-rækken havde `UNKNOWN`. Undersøg hvordan skade med ukendt returdato føres til næste GW. |
| Kobbie Mainoo | 80,0 → 0 | Ude af den bekræftede kamptrup. Årsag uverificeret. |
| Harrison Armstrong | 65,4 → 4 | Cameo frem for forventet lang spilletid. Nedre hale 2,24 %. Uafklaret årsag til udtagelsen. |
| Óscar Mingueza | 31,0 → 90 | Startede i ændret Palace-forsvar med Mitchell ude. Øvre hale 3,74 %. |

Det er en fejl i informationsgrundlaget at bruge en prognose fra 30. november som en frisk GW14-prognose ved deadline. Scenariernes næste-GW-felt `UNKNOWN` er derimod ikke i sig selv dokumentation for en implementeringsfejl. Dunk er et konkret spor til en test af tilgængelighed på flere leads. Ingen produktionskode er ændret uden en verificeret fejl. [Officielle data](https://fantasy.premierleague.com/api/bootstrap-static/) · [Fredagens holdnyheder](https://www.fantasyfootballscout.co.uk/2026/12/04/fpl-gameweek-14-team-news-fridays-live-injury-updates-2/) · [Bekræftede startopstillinger](https://www.fantasyfootballscout.co.uk/2026/12/05/3pm-team-news-jackson-starts-man-utd-game-delayed/)

## Pointafvigelser

Minutbetinget xP er gennemsnittet af mindst 20 oprindelige træk med præcis det observerede minuttal. Haler er inklusive og udglattet med ét træk i tæller og nævner.

| Spiller | Min. forventet → faktisk | xP → point | Diagnostisk konklusion |
|---|---:|---:|---|
| Caicedo | 63,5 → 90 | 2,69 → 16 | Betinget xP 3,49. Lang spilletid forklarer ca. 0,80 point af forskellen. Mål, assist, bonus og øvrig scoring dominerer. Øvre hale 0,25 %. |
| Mateta | 8,9 → 77 | 0,48 → 13 | MM undervurderede spilletiden markant. To mål og tre bonus bidrog yderligere. Præcis 77 minutter i to træk, så PM-andelen kan ikke isoleres. |
| Matheus Cunha | 51,0 → 68 | 2,98 → 14 | Spilletiden ligger inden for prognosespredningen. To mål og to bonus driver afvigelsen. Øvre hale 2,24 %. |
| Hume | 84,7 → 90 | 3,24 → 14 | Betinget xP 3,37. Mål, clean sheet og bonus dominerer. Øvre hale 1,75 %. |
| Tzolakis | 87,4 → 90 | 2,70 → 11 | Betinget xP 2,78. Clean sheet, redninger og bonus dominerer. Øvre hale 2,00 %. |
| Barcola | 67,6 → 59 | 3,32 → −2 | Rødt kort er den direkte forklaring. Nedre hale 0,75 %. De tre eksakte minuttræk er for få til betinget scoring. |

Diomande havde også en betydelig positiv pointafvigelse. De 90 minutter gav plads til clean sheet og defensive point. Struijk havde 3,04 xP betinget på 90 minutter mod 1,34 ubetinget og 6 realiseret. Det peger på både en minutkomponent og et gunstigt clean sheet-udfald. [Spiller-kamp-rækker og haler](observations.csv)

## Præcision efter horisont

Hver sammenligning er på 674 identiske spiller-kamp-rækker. GW12-origin er den registrerede GW12-udgave. GW13-origin bruger den seneste verificerede GW13-udgave.

| Mål-GW | Lead | MM MAE | Start-Brier | PM MAE | PM CRPS |
|---|---:|---:|---:|---:|---:|
| GW13 | 0 | 12,47 | 0,0905 | 0,997 | 0,671 |
| GW13 | 1 | 15,08 | 0,1139 | 1,072 | 0,718 |
| GW14 | 1 | 12,61 | 0,0861 | 1,196 | 0,783 |
| GW14 | 2 | 14,39 | 0,1083 | 1,189 | 0,792 |

Længere lead havde større minutfejl og dårligere start-Brier for begge mål-GW'er. PM's CRPS blev også dårligere, mens PM-MAE i GW14 var stort set ens. Kalenderafstand og forskellig kreds af kampe mellem issue og mål gør dette til en parret observation for to runder. Der er endnu ikke grundlag for en generel kurve over alle seks leads. [GW12-udvælgelse](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-research-mm-pm-v1-selection-gw12)

## Produktionsstatus

Den seneste GW15-kørsel fandt syv kildefejl og nul kampe. En separat kontrol af alle syv konfigurerede FotMob-inventarer gav HTTP 401. Previewet serverer stadig data fra 30. november med horisont til GW18. Derfor er foreløbig beslutningsstøtte fra andre datakilder og den verificerede produktion adskilt. [Producentkørsel](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/47654984548) · [Previewmanifest](https://pdamkier-del.github.io/fpl-analytics-app/mm-preview/chain-publication-sources.json)
