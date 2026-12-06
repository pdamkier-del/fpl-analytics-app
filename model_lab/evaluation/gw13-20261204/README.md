# GW13-audit, 2026/27

**Foreløbig audit af 675 spiller-kampe, 4. december 2026.** De ti officielle kampe var foreløbigt færdige, og FPL havde endnu `finished=false` og `data_checked=false` på runden. Der er 677 officielle spiller-kamp-rækker. De to uden prognose var G. Pickford (676) og Jones (677), begge med 0 minutter og 0 point. Fejlmålene bruger de 675 identiske observationer med prognose.

## Revision og tidsgrænse

Den registrerede GW13-udgave er `0b3f799bfb1eda89b0b18f49bf22507de4572200b562ce2bd2b23e06cdf85598`. Data blev frosset 30. november kl. 22.46.21 dansk tid. Producerjobbet var færdigt senest kl. 23.04.43, og offentliggørelsen var verificeret afsluttet kl. 23.16.47. GW13-deadline var 1. december kl. 19.30. Alle 11 komprimerede/fysiske arkivfiler og alle syv dekomprimerede JSON-filer matchede manifestets SHA-256. Den dekomprimerede forecastfil matcher også den serverede previewfil byte for byte (`b026f64cd8e1fd72feccc99372744d11598d26102fc207779eae18a637aff130`). Det semantiske forecast-id er `3aa790066afa1a3692a8b2e5b23dbc28bd6e30abb54e3e946432d36ec4ce4133`. Numerisk kode `161b67b6fb8786a38e78c245b92a03ad841575d8`, MM `individual-B-formation-pmf-preview.1`, PM `B_separate_nonpenalty_and_penalty_goals`, releasekæde `B-MM-PM-TS-v1`, TS v3 som arkivets referencekonfiguration. [Registreret udvælgelse](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-research-mm-pm-v1-selection-gw13) · [Originalarkiv](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-0b3f799bfb1eda89b0b18f49bf22507de4572200b562ce2bd2b23e06cdf85598) · [Producer](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46516783771)

Observationer er matchet på FPL-element og officielt kamp-id. Point er afstemt mod de officielle pointkomponenter for kampen. Den frosne **formbaserede FPL-reference** bruger feltet `ep_next` på samme udsnit. Feltet er numerisk identisk med `form` for alle tilgængelige spillere med positiv form i både GW12 og begge undersøgte GW13-snapshots. Der er afvigelser i den samlede population. [Kildekontrol](https://github.com/pdamkier-del/fpl-analytics-app/tree/audit/gw15-source-recovery/model_lab/evaluation/gw15-source-recovery) Aktuelle spillerstatusser bruges kun til årsagsundersøgelse efter scoring. [Officielle resultater](https://fantasy.premierleague.com/api/event/13/live/) · [FPL-kampe](https://fantasy.premierleague.com/api/fixtures/)

## Målinger

Bias er realiseret minus forventet. Lavere MAE, RMSE, Brier og log-loss er bedre.

| Mål | GW13 MAE | GW13 RMSE | GW13 bias | GW12 MAE | GW12 RMSE | GW12 bias |
|---|---:|---:|---:|---:|---:|---:|
| MM-minutter | 12,4575 | 22,4011 | −0,1007 | 12,3549 | 21,8519 | −0,2300 |
| PM-point | 0,9956 | 1,8313 | −0,0066 | 1,0886 | 2,1221 | −0,0523 |
| Formbaseret FPL-reference (`ep_next`) | 1,1428 | 2,1862 | +0,0652 | 1,1291 | 2,3128 | +0,0374 |

MM-start gav Brier 0,09040 og log-loss 0,28572. Deltagelse gav 0,08052 og 0,29902. Ved tærsklerne 60 og 90 minutter var Brier 0,09859 og 0,09216. Der var 80 numeriske randafvigelser i deltagelsessandsynlighederne inden for 1e−12 af den gyldige grænse. Scoringen afrundede disse til 0 eller 1 og klippede log-loss til [1e−12, 1−1e−12]. Arkivet er uændret.

De diskrete centrale 80 %-intervaller indeholdt 90,2 % af minutterne og 92,6 % af pointene. Masse ved 0 og 90 minutter og afrunding til hele point skaber spring i dækningen. Kalibrering pr. sandsynlighedsinterval og diskrete mid-PIT-optællinger findes i [audit.json](audit.json). Haler i [observationerne](observations.csv) er inklusive og beregnet som (1 + antal træk mindst lige så ekstreme i den angivne retning) / 401. Ved nul varians er z udefineret. Halerne er deskriptive og uden korrektion for 675 samtidige screeninger.

| Pointkomponent | MAE | RMSE | Bias |
|---|---:|---:|---:|
| Mål | 0,3203 | 0,9044 | −0,0488 |
| Assists | 0,1783 | 0,4928 | −0,0272 |
| Clean sheet | 0,2881 | 0,6851 | −0,0197 |
| Saves (76 målmænd) | 0,1595 | 0,3258 | −0,0203 |
| Bonus | 0,1664 | 0,4452 | +0,0032 |
| Defensive bidrag | 0,1951 | 0,4673 | +0,0361 |

PM-komponenterne er i FPL-point. De arkiverede scenarier har samlede point og minutter, så komponenternes separate sandsynlighedskalibrering kan ikke beregnes for alle seks. Minut- og pointresidualer har korrelation 0,537. På de 494 rækker med mindst 20 arkivtræk på præcis det realiserede minuttal faldt PM-MAE fra 0,7512 til 0,5656 og RMSE fra 1,6047 til 1,4072 ved betingning på disse træk. Faldet i MSE var 23,1 % på dette selekterede udsnit. Det er en efterfølgende diagnostik med både minut- og scenarieselektion og kan ikke fortolkes som en kausal andel for hele ligaen.

### Opdelinger og gentagelse

- MM-MAE for målmænd, forsvarere, midtbaner og angribere var 1,71, 16,32, 12,60 og 11,57 minutter. For rotation eller kort historik var den 22,75, mod 14,07 for faste og 7,21 for reserver. På 477 spillere mærket tilgængelige var MAE 16,74.
- For klubber med højst 96 timer mellem PL-kampe var minut-MAE 12,91 (408 rækker), mod 11,76 over 96 timer (267 rækker). Det er restitution mellem PL-kickoffs på klubniveau. Spillerens faktiske belastning og pokal- og europakampe kræver det fulde kilderegister. Frosset skadesstatus er tilgængelig. Fuld skadeshistorik og tid siden tilbagevenden er ikke verificeret i denne scoring.
- Arsenal (26,74), Forest (17,21) og Palace (16,50) havde de største minut-MAE. De største gennemsnitlige PM-afvigelser var Man City +1,02, Leeds −0,72 og Coventry +0,68. Mange klubbers samlede minutbias ligger nær nul, selv når startervalg fejler, fordi minutfordelingen er afstemt på holdniveau.
- Den eksisterende ugereview viser minut-MAE 12,32, 11,14, 10,77, 12,90 og 11,76 for GW8–12 ved ugereviewets egen arkivudvælgelse. Det alternative GW12-tal ovenfor bruger den registrerede prospektive udgave. GW13 ligger højt, men inden for den observerede variation. Spillermønstre kan endnu ikke betegnes som tilbagevendende ud fra denne sammenligning alene. [Ugereview](https://pdamkier-del.github.io/fpl-analytics-app/mm-preview/weekly-review/report.json)

## Afvigelser

| Spiller | Minutter forventet → faktisk | Point forventet → faktisk | Mest sandsynlige forklaring |
|---|---:|---:|---|
| Saliba | 0,25 → 90 | 0,01 → 3 | Modelsvaghed mistænkt i starter-/rollefordelingen. Han var tilgængelig i frosne FPL-data. Minut-z +14,11, øvre hale 0,75 %. Det var hans første kamp i sæsonen. Arteta havde før deadline varslet minutter i de kommende kampe. Kontrollér om signalet indgik i den frosne rolle- og lineupkilde. |
| Konsa | 84,67 → 0 | 3,88 → 0 | Sandsynlig fejl i starterfordelingen i samme forsvar. P(start) 93,4 %, minut-z −4,61 og nedre hale 3,24 %. Han sad på bænken, mens Saliba startede. Det er foreneligt med rotation og ændret konkurrence om pladsen. |
| Diomande / Milenković | 5,43 → 90 / 83,77 → 0 | 0,30 → 4 / 4,03 → 0 | FPL registrerede først sygdomsnyt om Milenković efter deadline. Diomandes start passer med den ændrede opstilling, men dokumenterer ikke i sig selv et én-til-én-skifte. |
| McAtee | 78,18 → 0 | 4,41 → 0 | FPL registrerede en baglårsskade efter deadline. Sen information er den bedst underbyggede forklaring. |
| Dalot / Havertz | 85,09 → 15 / 79,67 → 5 | 2,80 → 1 / 3,54 → 1 | Cameos i stedet for stærkt forventede starter. Minuthalen var 0,50 % for begge. Sandsynlig rotations-/rollefejl med uafklaret klubårsag. |
| Semenyo | 0 → 28 | 0 → 1 | Frosset FPL-tekst nævnte forventet retur 2. december. Den hårde udelukkelse gav ingen modelmasse til et comeback i denne kamp. Sandsynlig modelsvaghed i håndtering af forventet returdato. |
| Thomas-Asante | 45,48 → 90 | 2,69 → 13 | Største positive absolutte PM-afvigelse. To mål og tre bonus, med 1,37 realiseret xG. Øvre hale 2,00 %. Både starterafvigelse og kampudfald. |
| Yates | 15,32 → 81 | 1,10 → 10 | Start mod P(start) 13,7 %, mål og tre bonus med 0,08 realiseret xG. PM-z +5,78, øvre hale 0,75 %. Starterisiko og scoringsvarians. |
| Bergvall | 11,29 → 45 | 0,52 → 7 | Indhop med mål og bonus. Øvre hale 0,75 %. Almindelig scoringsvarians i et usædvanligt udfald. |
| Van Hecke | 86,13 → 45 | 4,78 → 0 | Største negative absolutte PM-afvigelse. Kort spilletid og gult kort gav 0. Minuthale 4,24 %, pointhale 5,74 %. Klubårsag til udskiftningen uafklaret. |
| Tavernier | 87,09 → 28 | 5,75 → 1 | Cameo frem for forventet lang spilletid. Nedre minuthale 4,24 %. Træner Marco Rose forklarede efter kampen, at Tavernier var syg samme morgen. Sandsynlig ny information efter deadline. |
| Haaland | 84,96 → 90 | 4,81 → 8 | Mål og to bonus. Øvre pointhale 22,94 %, forenelig med normal kampvarians. |
| Wirtz | 80,39 → 90 | 5,35 → 10 | Mål og tre bonus. Øvre pointhale 17,71 %, forenelig med normal kampvarians. |
| Nicolas Jackson | 68,77 → 73 | 3,79 → 2 | Spilletiden var tæt på prognosen. Ingen offensive returns ved 0,18 xG og 0,01 xA. |
| Elvedi | 87,00 → 77 | 3,82 → 1 | Høj forventning til en fuld kamp, observerede 77 minutter, nedre minuthale 2,99 %. To fremmødepoint minus ét for indkasserede mål. |

[Artetas opstillingsforklaring](https://www.fantasyfootballscout.co.uk/2026/12/03/fpl-notes-arteta-on-saliba-konsa-benching-rice-update/) · [Roses forklaring om Tavernier](https://www.fantasyfootballscout.co.uk/2026/12/03/fpl-notes-de-cuyper-nears-ban-why-tavernier-was-benched/) · [Bournemouths officielle kamprapport](https://www.afcb.co.uk/news/2026/december/02/match-report-v-brighton/)

## Forskningshypoteser

1. **Startfordelingen ved tæt program.** Test om hvile under 96 timer og faktisk belastning over 14 dage forklarer ekstra startfejl for rotationsspillere efter kontrol for position, hold og kampstyrke. Frys inddeling og evaluér på senere runder.
2. **Tilbagevenden efter skade.** Test om frosne forventede returdatoer, der ligger før kampstart, kan skelne mellem sikre fravær og comeback med få minutter. Sammenlign kalibrering for 0, 1–59 og 60+ minutter ved samme informationsfrist.
3. **Rolle og trupændring i forsvar.** Undersøg, om fejl i rangeringen af forsvarere koncentreres om nylige klub- eller rolleskift og konkurrence om den samme plads. Sammenlign starter-Brier for disse grupper med samme fordeling over hold og position.
4. **PM efter spilletid.** Gentag minutbetingningen med foruddefinerede minutgrupper og separat rapportering for eksakt match, grovere match og utilstrækkelig scenariestøtte. Undersøg især mål og defensive point, før størrelsen af minutbidraget generaliseres.

## GW14 og drift

Den sidste friske produktionskørsel fik syv kildefejl og nul indlæste kampe. En separat kontrol returnerede HTTP 401 for alle syv konfigurerede FotMob-inventarer. Den eksisterende gate stoppede derfor før PM-beregning og publicering. Previewet serverer stadig originalen med GW13–18. Freshness- og GW-kontrollerne i transferappen blokerer aktuelle beregninger på den revision. GW14-deadline er 5. december kl. 12.00 dansk tid. [Producentfejl](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/47292848829) · [Aktuelt manifest](https://pdamkier-del.github.io/fpl-analytics-app/mm-preview/chain-publication-sources.json)
