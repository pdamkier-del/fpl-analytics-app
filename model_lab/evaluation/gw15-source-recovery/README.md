# GW15-kildekontrol og adgangsafklaring

## Status 6. december 2026

Den eksisterende B-kæde er stoppet i indsamlingen. [GW15-jobbet](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/47654984548) rapporterer 7 kildefejl og 0 kampe. En gentaget GET til hver af de syv eksisterende FotMob-inventarruter returnerede HTTP 401 med tomt svar og afvisningsheaderen `x-mas-rejected: missing`. Svaret passer med et adgangskrav før dataudlevering. Den præcise leverandørpolitik og muligheder for licenseret automatisering er ikke bekræftet. Workspace-status viste ingen tilknyttede secrets eller outbound-identiteter. Det [serverede manifest](https://pdamkier-del.github.io/fpl-analytics-app/mm-preview/chain-publication-sources.json) peger stadig på den verificerede udgivelse fra 30. november. Ingen produktionskode, prognose eller preview er ændret.

## Verificeret adgang og datadækning

| Område | Verificeret kilde og indhold | Det låste input mangler |
|---|---|---|
| Premier League | FPL `fixtures`, `event/{gw}/live` og stikprøve fra `element-summary/{id}`. Kickoff, modstander, hjemme/ude, spilleminutter, starter, FPL-point, FPL-hændelser, kort, saves, bonus/BPS og xG/xA pr. spiller-kamp, samt fase og endelighedsstatus. 130 endelige kampe i GW1–13 og 10 foreløbige i GW14, 22 starter pr. kamp, 9.267 matchede spiller-kamp-rækker. FPL viser 60 planlagte kampe i GW15–20. | Taktiske roller og bænke, præcise udskiftningstidspunkter og eventkæder som den eksisterende PM-kæde bruger, samt den eksisterende FotMob-ratingserie. |
| Europæiske kampe og nationale pokaler | UEFA's officielle matchcentre har verificerbare kampe, opstillinger og statistik. FA og EFL har officielle kampoversigter. | Automatisk komplet observation af spillernes deltagelse, minutter inklusive evt. forlænget spilletid, formationer, roller og rating på tværs af CL, EL, Conference inkl. kvalifikation, FA Cup og EFL Cup er ikke verificeret. En officiel kampoversigt alene kan verificere holdets kalender, men ikke spillerens belastning. |
| Roller og formationer | FPL-position (GK/DEF/MID/FWD) og den retrospektive startmarkering. UEFA og klubkilder kan krydstjekke enkelte opstillinger. | FPL-position kan ikke erstatte starter-rolle, formationsslot, bænk eller faktisk position. |
| Skader, karantæner og tilgængelighed | FPL `status`, nyhed, `news_added` og de rundeafgrænsede spillechancer. Officielle klubnyheder kan verificere enkeltsager. | En komplet medicinsk historik og kamp-for-kamp prognose til lead 1–5. FPL-status er ikke en observation af alle turneringer. |

Kilder [FPL-bootstrap](https://fantasy.premierleague.com/api/bootstrap-static/) · [FPL-kampe](https://fantasy.premierleague.com/api/fixtures/) · [FPL-rundeudfald](https://fantasy.premierleague.com/api/event/14/live/) · [UEFA-matchinformation](https://www.uefa.com/news-media/mediaservices/informationkits/competitions/uefachampionsleague/2026/match/2048065/) · [FA Cup](https://www.thefa.com/competitions/thefacup/fixtures) · [EFL](https://www.efl.com/competitions/carabao-cup/)

## Autoriseret vej tilbage til automatisk kørsel

1. **Bevar samme feed hvis det kan licenseres.** FotMob skal bekræfte en understøttet server-til-server-adgang for disse konkurrencer og tilladelse til automatiseret indsamling, arkivering og publicering af afledte prognoser. Et fungerende website-svar beviser ikke adgang til en produktions-API.
2. **Autoriseret alternativ.** Sportmonks v3 og API-Football v3 dokumenterer automatiske matchfeeds, opstillinger, positioner og spillerstatistik. Opta er også en licenserbar mulighed for officielle detaljerede PL-data. Det konkrete abonnement skal verificeres pr. sæson og konkurrence, inklusive FA/EFL og UEFA-kvalifikation. Brug et dedikeret read-only API-secret i runneren. Der er ikke bestilt et abonnement eller sendt en ekstern henvendelse.
3. **Godkend kilden mod kendte kampe.** Hent faktiske payloads for mindst én kendt afsluttet kamp pr. relevant konkurrence, og verificér fuld dækning efterfølgende. Kræv entydig spiller- og holdidentitet, kamp-id og UTC-kickoff, starter/indhopper, minutter, formation og position, matchhændelser og tidsstempler. Skeln mellem verificeret nul, fravær og uobserveret. Kontrollér ratings og xG for definitions- og skalaækvivalens. En anden udbyders rating må ikke lægges ind i en model trænet på FotMob-ratings uden dokumenteret paritet.
4. **Prøv shadow-run før deployment.** Behold den eksisterende numeriske reference. Kræv dækningskvittering, checksums, verificeret datacutoff og reproducerbar MM → PM med fælles scenarietræk. Kør TS v3 og v4.1 på samme verificerede trup, priser og scenarier for 0–3 førstetræk, med og uden BB, og FH/BB i GW15–19. Rapporter hver rho, rå netto-xP, vægtet mål og resterende FT pr. GW. Foretag separat readback af publiceret preview efter en vellykket deploy.

Kilder [Sportmonks, dækningskontrol](https://www.sportmonks.com/blogs/football-api-coverage-finder/) · [Sportmonks, lineups og formationer](https://docs.sportmonks.com/v3/tutorials-and-guides/tutorials/lineups-and-formations) · [API-Football, API-kontrakt](https://www.api-football.com/documentation-v3) · [Opta, datalicens](https://optaplayerstats.statsperform.com/en_GB/about)

## Separat MM-fallback

[Preflight](official_fpl_preflight.py) og [datakvittering](source-receipt.json) viser, at en Premier League-only variant kan få et kontrolleret grundlag for starts og minutter. Det er ikke en valideret prognose. En sådan variant skal bruge observerede PL-minutter som observeret del af belastningen og angive spillerbelastning uden for PL som ukendt. Enhver timing, rolle eller tilgængelighed uden dækning skal fremgå af outputtet. Træning, scoring og beslutningsbrug skal være adskilt fra produktionen. En sammenligning kræver fælles spiller-kampe, samme cutoffs og særligt rapporteret intervaldækning for spillere med tæt kalender, ukendt belastning og retur fra skade. Indtil paritet og kalibrering er målt, er der ingen fallback-xP eller TS-anbefaling.

**Dunk som datatest.** I cutoff-snapshottet 30. november var status `d` og next-round-chance 75 for origin GW13. Den arkiverede GW14-række var `UNKNOWN` som lead 1. I det aktuelle FPL-snapshot er han status `i` med ukendt returdato og 0 chance. Samme `news_added`-værdi forekommer før og efter statusændringen, så den kan ikke alene datere selve overgangen. Kontrollér, at en ny præ-deadline GW14-origin henter sin egen næste-runde-status, mens en lead 1-prognose registrerer manglende sikker viden om returdato. Datakæden må aldrig bagudføre det senere skadeslabel som viden 30. november.

## Formbaseret FPL-reference

Kontrollen bruger eksakt numerisk lighed og bekræfter sammenfaldet for samtlige tilgængelige spillere med positiv form i fire snapshots. Råfeltet er stadig `ep_next`; den analytiske betegnelse er **formbaseret FPL-reference**. For hele populationen findes afvigelser, overvejende i andre tilgængelighedsstatusser. Kontrollen forklarer ikke FPL's interne formel. Metric-værdierne fra tidligere audit ændres ikke. Ingen aktuelle transferpakker må tildeles kampbaseret xP fra dette felt.

| Snapshot | Tilgængelige med positiv form | Alle numeriske rækker |
|---|---:|---:|
| 6. december | 353/353 | 638/679 |
| Frosset GW12 | 348/348 | 645/674 |
| Frosset GW13, 28. november | 337/337 | 644/674 |
| Frosset GW13, 30. november | 332/332 | 640/675 |

Den aktuelle seks-GW-beregning afventer en understøttet, valideret datakilde. Resultater fra den gamle reference, empirisk PL-kildedækning og prognoser fra produktion har hver deres informationsgrænse.
