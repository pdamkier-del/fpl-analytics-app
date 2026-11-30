# FPL Model Lab · Godkendelsesaudit af fase 1

30. november 2026. Auditeret revision `faabfefcea9fd4b32fd3cb68d650f49e607327e2` fra draft PR #79. Numeriske referencer er MM/PM `161b67b6fb8786a38e78c245b92a03ad841575d8` og B-manager `5984798ac567340f9693c489c24b08f7f0e7d26a`.

## Afgørelse

**Godkendt inden for afgrænsningen statisk læsevisning, identitetskontrol af originalarkiver og seriel offline-reproduktion af den frosne referencekæde.** Reproduktionen gælder den dokumenterede GW13–18-kapsel med arkiverede upstream-mellemprodukter og de syntetiske TS-starttilstande. TC’s full-half-arkivparitet og autoriseret live round-trip for nye registertyper står uden for godkendelsen.

**FAIL som eksekverbart fundament for en Model Builder med udskiftelige operatorer.** Valideringen accepterede enheder uden for kontrakten, en selvforseglet ændring af de fælles scenarioindeks og en komposition med ukendt operator. To overlappende PM-afbrydelser efterlod desuden en midlertidig funktion i den globale runtime. Den fastlåste reference var reproducerbar trods disse arkitekturproblemer. [Maskinlæsbar rapport](PHASE_1_AUDIT.json) · [Draft PR #79](https://github.com/pdamkier-del/fpl-analytics-app/pull/79)

## A · Biblioteket

Alle **729 definitioner og 2.295 direkte afhængigheder** blev kontrolleret for identitet, reference, kilderevision og grafstruktur. En uafhængig grafvandring genskabte alle 729 transitive lukninger. Alle 290 LaTeX-udtryk blev kompileret til MathML, og den genererede biblioteksfil var byteidentisk med Pages. Det beviser formelvisning og grafstruktur. Formlernes betydning og hver enkelt afhængighed har særskilte resultater i JSON.

| Kontrol | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: |
| Definitioner · semantik | 99 | 56 | 6 | 568 |
| Direkte afhængigheder · semantik | 105 | 3 | 0 | 2.187 |

De semantiske resultater gælder den kontrol, der er angivet pr. række. Rækkeformat og udskiftelighed har særskilte statusfelter. Alle rækker og kanter mangler en fuld, maskinlæsbar kombination af datatype, form, definitionsmængde og bindende portregler. Kataloget har anvendelige enheds- og typeetiketter til læsning. Kompatibilitetskontrol kræver en bindende portkontrakt. [Katalogvalidering](catalog.py) · [Uafhængig grafkontrol](audit_phase1_catalogue.py)

### Bekræftede regneoperationer

- MM’s referencekvittering og de uafhængige kontroller af 42 syntetiske fordelinger reproducerede minutmiddel, sandsynlighed for deltagelse, tærsklerne 60 og 90 minutter samt totalforventning med særskilt fallback for tom cameo- eller startermasse. En fysisk tidslinje bruger regulære 0–90-intervaller og 900 markspillerminutter plus 90 målmandsminutter pr. hold. Det officielle FPL-minuttal er en anden måling. [MM-replay](mm/replay-evidence.json) · [Fysisk kernel](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/src/fpl_v1_1_model/experimental_physical_timeline.py#L123-L227)
- En separat regneoperation beregnede point og kendt 2026/27 event-BPS for 1.422 optrædener i 48 prøvetræk. FPL’s to fremmødepoint ved mindst 60 minutter er adskilt fra BPS’ seks fremmøde-BPS ved mere end 60 minutter. Strafmissets diagnostiske værdi tælles én gang via negative point. 2025/26-baggrundsproxyen bruger gulv af CBI delt med to. Den aktive 2026/27 BPS-regel bruger delt med tre, når den har de rå aktionstællere. Aktiv B bruger arkiveret baggrund for ikke-simulerede tællere. [Pointregnskab](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/src/fpl_v1_1_model/point_accounting.py) · [BPS-regel](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/src/fpl_v1_1_model/bps.py#L62-L112)
- Uafhængige regneeksempler verificerede 28 historikfeatures og 11 BPS-vægtninger. En observation med samme tidsstempel som cutoff blev udeladt i begge testede historikfunktioner. Deadline-komponenternes sæsonhistorik tillader `available_at <= cutoff`. Et eksplicit valg af grænse er nødvendigt pr. port. `known_at` i nogle ældre kilder er et dokumenteret kickoff+3/4 timers estimat. Brug de historiske tidsestimater som proxyer for udgivelsestid. [Performance-features](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/scripts/run_v4_performance_rating_experiment.py#L106-L151) · [Deadline-komponenter](https://github.com/pdamkier-del/fpl-analytics-app/blob/161b67b6fb8786a38e78c245b92a03ad841575d8/src/fpl_v1_1_model/deadline_components.py#L21-L57)
- 48 økonomitilfælde bekræftede salgspris, hit, buffer og FT-opsparing i almindelig TS. B-scoreren gennemgår bænkens lovlige delmængder og vælger efter størst antal udskiftninger og derefter nomineret prioritet. Den historiske afregner udskifter sekventielt. De to metoder har forskellige identiteter. [TS-økonomi](https://github.com/pdamkier-del/fpl-analytics-app/blob/5984798ac567340f9693c489c24b08f7f0e7d26a/src/fpl_xpts/transfer_planner.py#L73-L107) · [B-scorer](https://github.com/pdamkier-del/fpl-analytics-app/blob/5984798ac567340f9693c489c24b08f7f0e7d26a/scripts/b_preview_ts.py#L21-L51) · [Historisk afregner](https://github.com/pdamkier-del/fpl-analytics-app/blob/5984798ac567340f9693c489c24b08f7f0e7d26a/src/fpl_xpts/season_replay.py#L376-L427)

### Væsentlige fejl og dækningsgrænser

| ID | Status | Evidens og konsekvens |
| --- | --- | --- |
| A-PERF-UNIT | FAIL | 12 af de 13 `perf_r3_*`-felter har enheden `score`, selv om vægtede middelværdier bevarer målenheden. Eksempelvis minutter, procent, antal eller xG. Rating-proxyens scoreenhed består. |
| A-PRODUCT-UNIT | FAIL | 21 performance × rolle-interaktioner er mærket `product`. Rolleandelen er dimensionsløs, så minutter, hændelsesantal eller score skal videreføres fra inputtet. `product` er operationen og kan ikke bruges til portkontrol. |
| A-BPS-UNIT | FAIL | De 11 `pm.hist_*`-rater og `hist_n` bruger `scalar` som enhed. Beregningen bevarer BPS pr. 90 minutter for raterne og antal for `hist_n`. |
| A-IDENTITY | FAIL | `fpl_element` og `ts.id` er samme sæsonbundne FPL-nøgle. `team_id` og `ts.team` er samme klubnøgle i snapshots, hvor forekomsten er bunden til samme sæson og cutoff. Snapshot og upstream-id gav samme mapping for 674 spillere. Aliasreglen mangler i kataloget. `ts.id ← player_uuid` er en antaget beregningsretning. `project` læser id direkte fra forecastet. |
| A-SEMANTIC-MISMATCH | FAIL | `ts.position` læser det officielle `position`-felt via en fast afbildning. Den deklarerede `pos`-kant beskriver en anden lineage end det læste forecastfelt. `ts.data_asof` tager maksimum af PM-inputtid og målmandsevidens. Kun førstnævnte er repræsenteret som direkte historikcutoff. TS-snapshotformlen mangler det eksplicitte krav `decision_at <= now`. `ts.guard.virtual_team`’s deklarerede verificerede udførelse er ingen obligatorisk reference i det generiske register. |
| A-SEMANTIC-MISMATCH | FAIL | `pm.ordinary_intensity` viser gulv ved nul. Koden afviser residualer under −1e-12. Det blev reproduceret med en syntetisk overtegning af egenmålsbudgettet. `pm.p_yellow` og `pm.p_red` mangler den eksplicitte nuleksponerings-/nulhazardgren, som returnerer begge kortsandsynligheder lig nul. |
| A-TIME | FAIL | En deklareret kant fra `ts.actual.minutes` til PM-målintensitet blev accepteret af eksportøren i en negativ kontrol. Den faktiske anbefalingsgraf indeholder ingen `ts_outcome`-forfædre. De 876 kanter med anden kantetiket end inputpostens tidslag er kandidater til særskilt tidskontrol. |
| A-EDGE-COVERAGE | FAIL | Fjernelse af minutkanten fra `pm.appearance_pts` gav stadig en gyldig eksport. `pm.ordinary_intensity` mangler desuden kodet fejldomæne, og GK-kvitteringens tidspunkt mangler som direkte input ved samlet cutoff. Komplet dækning af aktive runtime-reads kræver et særskilt bevis. |
| A-PROVENANCE | FAIL | 67 poster blander oprindelseskategorier, fordelt på `derived_or_estimated_pending`, `derived_or_estimated` og `derived_or_observed`. Historisk metode, frosset parameter og tilgængeligt input bør have separate statusfelter. For eksempel er den valgfri save-tilt kategoriseret særskilt og ubrugt i det aktive fixture-build. |
| A-SEMANTIC-COVERAGE | NOT TESTED | De øvrige 568 definitioner og 2.187 kanter har dokumenteret strukturgennemgang. Selvstændigt formel- eller dataflowbevis er åbent for hver af disse rækker. |

82 definitioner er eksplicit delt. Ens beskrivelsestekst blev gennemgået som tegn på mulige dubletter. Fast og langsom rollehistorik har forskellige vægte, og ugentlige minut- og pointvektorer har forskellige enheder. Bevar spiller-UUID særskilt fra FPL-id, og bevar PM’s kontrolexponering særskilt fra den endelige MM-minutfordeling. [Fælles definitioner](shared.json) · [Audit på felt- og kantniveau](PHASE_1_AUDIT.json)

### Seks afgrænsede ukendte

| Definition | Status | Konsekvens |
| --- | --- | --- |
| `unknown.provider_tackles_alias` | BLOCKED | Det generiske providerfelt kan ikke erstatte verificerede tackles won i DefCon/BPS. |
| `unknown.physical_to_fpl_clock` | BLOCKED | Det regulære simulerede minutbudget kan ikke håndhæves på observerede FPL-minutter. |
| `pm.unknown.penalty_winner_assists` | BLOCKED | Den aktive model har ingen verificeret forekomstmodel for assist ved fremtvunget straf. |
| `pm.unknown.own_goal_touch_assists` | BLOCKED | Assist fra angribers berøring før modstanderens selvmål er ikke en verificeret hændelse i B. |
| `pm.unknown.dismissal_transition` | BLOCKED | Kortpoint/BPS kan registreres. Et rødt kort udløser ingen simuleret udvisning eller ændret efterfølgende målproces. |
| `ts.tc.active_archive_input` | BLOCKED | TC-skift kan ikke reproduceres for denne origin. Arkivet mangler det særskilte full-half-input. |

Grafen holder de seks ukendte uden for aktive input. Den statistiske effekt er ukendt. [Feltregistret](PHASE_1_AUDIT.json)

## B · Udskiftelighed og koblinger

MM og PM har 29 dokumenterede stadier uden maskinvaliderede stadieporte. TS har 14 stadier med beskrivende inputtyper og outputetiketter. TS’s katalogvalidator kontrollerer outputetiketter mod de samme katalogposter. Den udfører ingen krydsvalidering af inputform, enhed eller operatorversion mellem stadier. En ugyldig TS-outputselector blev accepteret. [MM-stadier](mm/operator.json) · [PM-stadier](pm/operator.json) · [TS-stadier og komponenter](ts/operator.json)

| Grænse | Hvad kan bruges nu | Hvad kræver en eksperimentel adapter |
| --- | --- | --- |
| MM `prepare_origin` | Kør frossen PR9 på autentisk historie, target, provenance, GK-snapshot og PM-data. | Anvend en alternativ fittet minutmodel eller parametre fra et eksternt manifest. Pakkeimports og upstream-featurebyg er faste. |
| MM `prepare_kernel` | Udskift tilberedte spillerparametre og send en joint rollefordeling. Returnerer `PhysicalKernel` med momenter og `sample(rng)`. | Helt alternativ minutoperator, konfigurerbart Sobol-antal, typed og valideret eksport af tidslinjer samt propagation fra ændret upstream-parametrisering. |
| PM `score_shared_draw` | Accepterer eksplicit tidslinje, kendte `MatchSimInput` og fixture-RNG. Et valgfrit `kernel=` kan udskifte hele event-/scorekaldet i en isoleret Python-test. `point_components` og `nonbonus_total` er genbrugelig deterministisk afregning uden RNG. | Fri udskiftning af pointtabel, defcon-, kort-, penalty-, goal- eller BPS-model med deklareret input/output kræver særskilte porte. Den aktive eventkernel læser scoreren og BPS-hjælpere via globale modulreferencer. |
| PM `run_shared_point_batch` | Genskab den originale kombinerede MM/PM-kæde og bevare draw-rækkefølgen. | Isoleret batch-dispatch og plug-in pr. stadium. Batch-wrapperens patch deles af overlappende kald i samme proces. |
| TS `score_shared`, `apply_squad`, `settled_points` | Selvstændige kald til fast scenariescore, økonomisk transition og historisk afregning. | Udskiftelig autosub-/kaptajnspolitik, enhedskontrol og verificeret outcome til settlement. `apply_squad` delegerer FT-reglen til kaldende politik. |
| TS v3/v4.1 og chips | To frosne arme via `plan_chip_free`. Den underliggende `PlannerConfig` kan konstrueres i et separat eksperiment. FH/WC/BB/koordinator og WC/BB føres gennem `recommend` som resultatselectorer. | Vilkårlig TS-diskontering fra manifest, versioneret udskiftning af chipoperator eller kørselsplan. Resultatselectorerne er metadata. Resultaterne afhænger af faste imports, SciPy/HiGHS og patching af shortlist og scorer. |
| TC `assess_tc` | Separat callable med verificeret gzip-CSV, beholdt XI og separat cutoff-/SHA-kvittering. | Matching originalt full-half-input og afgrænset kobling til B-managerens kombinerede vej. Det almindelige B-preview videregiver ingen `tc_bytes` til den låste managerkørsel. |

MM/PM og TS skal køres i hver sin proces, fordi de binder forskellige checkouts med delte modulnavne. Begge bindere ændrer `sys.path`. MM’s fixture-seed er `93000000 + ordinal` med 400 træk, og den frosne fysiske kernel bruger 128 Sobol-tilstande med seed 20261024. MM og PM bruger samme fremadskridende fixture-RNG. Ændret RNG-forbrug i PM kan derfor ændre **senere** MM-tidslinjer i samme kamp. Det retfærdiggør en koblet referenceprofil og en separat, versioneret eksperimentprofil ved fremtidig uafhængig intervention. TS læser de oprindelige aligned vektorer. TC har en anden kilde og egen RNG-kontrakt. [MM-adapter](mm/adapter.py) · [PM-adapter](pm/adapter.py) · [TS-adapter](ts/adapter.py)

## C · Interventioner

| ID | Status | Forsøg og resultat |
| --- | --- | --- |
| C1 | PASS | TS v3 → v4.1 ændrede objektiv-/beamvægte og transfersti. De seks shortlist-suffikser, syntetisk starttilstand, forecast, minuttræk og pointtræk var identiske. Testen brugte det arkiverede MM/PM-output som fast input. |
| C2 | PASS | Én ekstra fremmødeenhed blev tilføjet gennem et isoleret scoringskald. 1.422 optrædener ændrede præcis ét point. MM-momenter, alle 48 tidslinjer, hændelser, BPS, bonus og den afsluttende RNG-state var identiske. |
| C3a | PASS | Ændring af én spillers nominelle startvarighed fra 72 til 44 minutter ved den tilberedte MM-grænse ændrede den analytiske forventning fra 45,235 til 42,168 minutter. Fem af 48 tidslinjer og fem fælles PM-pointresultater ændrede sig. Begge hold bevarede den fysiske kontrakt. |
| C3b | BLOCKED | Genberegning fra ny MM-parameter til TS kræver en dispatcher og en generisk port til at levere et nyt verificeret MM/PM-output. |
| C4a | PASS | Manglende tidslinjespiller, forkert draw-antal, ugyldig checksum og beslutning ved deadline blev afvist. Kataloget afviste ukendt endepunkt, cyklus og tidslaget som ukendt navn. |
| C4b | FAIL | Forskudte draws for én spiller med uændrede marginaler, selvforseglet prognose med timer i minutvektor, forkert enhedsbetegnelse og ukendt operator med negativ rho blev accepteret. Det oprindelige digest afviser enhver byteændring. Nye inputs kræver desuden type- og scenarievalidering. |
| C5 | PASS | Gendannet MM/PM-reference var eksakt identisk på momenter, tidslinjer, hændelser, point og RNG. TS v3 gentaget efter v4.1 matchede hele den oprindelige anbefaling. De fulde arkivreplays matcher også deres lagrede referencefelter. |
| C6a | PASS | En injiceret undtagelse i hver seriel MM/PM- og TS-kontekst genetablerede de testede funktioner, herunder `joint_simulator.simulate_match`, scoringsaliaser og snapshot-funktioner. |
| C6b | FAIL | To PM-batches blev afbrudt med krydsende exit-rækkefølge. Den første fjernede den andens patch. Den anden genetablerede den første patch efter afslutning. Forsøget reproducerede racen deterministisk. Binderens `sys.path`-ændring består også efter seriel fejl. Testen ryddede sin patch op i `finally`. |

Interventionerne blev kørt som offline kontrolforsøg med syntetiske inputs eller originale publicerede inputs, som var låst i forsøget. [Reproducerbare forsøg](audit_phase1.py)

## D · Arkiver og register

| Kontrol | Status | Resultat |
| --- | --- | --- |
| D1 · Original prognose og input | PASS | 12 release-assets, 34 ZIP-medlemmer og ni forecast-koblede inputchecksums verificeret. Publiceringskvitteringen dokumenterer 28. november kl. 23.09 dansk tid, efter cutoff kl. 22.38 og før deadline 1. december kl. 19.30. Hovedmanifestets `publication_at` er null. Brug den særskilte verificerede release-kvittering til før-deadline-bevis. |
| D2 · Numeriske referencekvitteringer | PASS | MM/PM over 60 kampe og 24.000 fælles kamptræk matchede tidligere kvitteringer. TS fra original forecast matcher sine referencefelter og 43 rangerede kandidatsæt. Vægttid er udeladt fra numerisk identitet. 122 regressionstests i MM/PM og 92 i B-manager bestod. |
| D3 · Original TC | BLOCKED | Original Release, input-ZIP, actions-inventar og den oprindelige Pages-kilde gav ingen cutoff-matchet full-half kvittering eller original serie til og med GW19. TC-paritet kræver cutoff og input for den samme origin. |
| D4 · Neon-skema og recovery | PASS | Uændret migration 001 på midlertidig PostgreSQL 17 persistede og genindlæste operatorversion, konfiguration som `input_reference`, komposition, forsøg og evaluering i nye forbindelser. To ejere blev adskilt af RLS. Det offentlige Render-healthkald rapporterede migration 1, genfundet probe, ejerisolation og rollback. |
| D5 · Idempotens, immutabilitet, checksums | PASS | To samtidige gentagelser gav én indsættelse. Samme id med ændret payload blev afvist. Databasen afviste klientrollens forsøg på at opdatere og slette. Checksumfejl blev afvist ved læsning, og en afbrudt transaktion efterlod ingen række. |
| D6 · Track- og referencekontrakter | FAIL | Nøglen og applikationens læsning adskiller de tre tracks. Databaserollen kan se alle tre tracks for **samme ejer** ved direkte opslag uden trackfilter. Skemaet accepterede en komposition med referencer til fraværende version/konfiguration, og en checksumfejl kan skrives via direkte indsættelse. Applikationen opdager sidstnævnte ved readback. Databasen håndhæver ejerisolation. Applikationen håndterer track-navnerum og checksums. |
| D7 · Autoriseret live forsøgsrecord | BLOCKED | Public health rapporterede `owner_grant_configured=false`. Ingen autoriseret live round-trip for nye kompositioner eller aktivering af en observationsarm er verificeret. |

[Original forecast-release](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-forecast-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164) · [Permanent input-release](https://github.com/pdamkier-del/fpl-analytics-app/releases/tag/fpl-replay-input-2026-27-gw13-b5bac3d25932536500d32d8ccce0f6d16ee9a29fab7bfdb07eb1447f03ca3164) · [Kørslen der skabte inputarkivet](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46191586235) · [Neon-migrationen](https://github.com/pdamkier-del/fpl-analytics-app/blob/5984798ac567340f9693c489c24b08f7f0e7d26a/service/archive_migrations/001_archive.sql)

## Prioriteret implementeringsplan for Model Builder

| Prioritet | Ændring | Accepttest |
| --- | --- | --- |
| P0 · Porte og identiteter | Indfør versionerede, validerbare porte for MM-tidslinje, kampbaseret eventledger, ugentlige scenarier, managerinput og anbefaling. Fastlæg enheder, fysiske kontra officielle minutter, FPL-penges enhed, spillernøgle, fixture, sæson, cutoff/known-at og scenarieorden. | Afvis enhedsskift, forkert dtype/form, ensidigt scenarieskift, forkert fixtureordinal, ukendt operator, brutte referencer og fremtidige labels. Kontrollér semantisk duplikation ved samme snapshot. |
| P0 · Isolation og dispatch | Kør versionsfastlåste workers i separate processer. Vælg operator og schema via et eksplicit register. Hold levende funktioner og konfiguration særskilt fra katalog og UI-selectorer. Frys referencens eksisterende RNG-forbrug. | To overlappende workers med afbrydelse giver samme resultat som seriel kørsel og efterlader ingen ændret alias eller importsti. Ugyldig selector afvises, før der køres noget. |
| P1 · Første operatørudskiftninger | Fastlæg en ren pointregel fra uforanderlige hændelser og en typed TS-planport med separate shortlist- og objektivparametre. Udvid dernæst til en konfigurerbar MM-port. | Kør C1–C6 mod det samme arkiv og de samme inputs. En PM-pointregel påvirker kun point, og MM-varianten genberegner PM og TS med eksplicit scenarieproveniens. Gendannet konfiguration gengiver den frosne reference eksakt. |
| P1 · Datakontrakt og testdækning | Ret dokumenterede enheds- og domænefejl. Prioritér de resterende semantiske kontroller omkring nye ports, dokumentér antaget alias og skeln reference, observation, hypotese og beslutning. Brug testprober eller deklareret kildeinput ved hver maskinrelevant kant. | Reviderede definitioner og portkanter har navngivne verificerede invariants. Eksplicit ukendt er et stop, når porten kræver værdien. |
| P2 · Register og brugerflade | Genbrug Neon. Validér referencer, checksums og trackgrænser før capture, og afgør om track skal være en databasetvang eller et ejerisoleret navnerum. Publicér i første omgang kun en læsbar manifestbygger med validering og kapacitetsafgrænsning. | Referencer læses tilbage med samme owner, track, version og hash. Fejl ved skrivning er atomiske, og oprettelse af en lab-komposition påvirker ingen aktiv reference eller observationsprotokol. |

TC kan tilsluttes, når en ny origin har sit eget verificerede full-half-input. Bevar den historiske mangel i arkivkvitteringen.

## Reproduktion

Følg [Model Lab-runbooken](README.md) for rene worktrees, forecasthentning, input-ZIP og runtimepinde. Kør hver kommando i sin egen Python-proces. `FPL_TEST_POSTGRES_URL` skal pege på en midlertidig lokal testdatabase. I eksemplet er `EVIDENCE` en eksisterende midlertidig mappe, og `forecast-release.json` og `input-release.json` er GitHub Releases-respons med `id` og `assets`.

```sh
python -m model_lab.audit_phase1_catalogue --frozen "$FROZEN" --manager-runtime "$MANAGER_RUNTIME" --out "$EVIDENCE/catalogue.json"
python -m model_lab.audit_phase1 match --frozen "$FROZEN" --out "$EVIDENCE/match.json"
python -m model_lab.audit_phase1 ts --manager-runtime "$MANAGER_RUNTIME" --release "$LAB_TMP/release" --out "$EVIDENCE/ts-intervention.json"
python -m model_lab.audit_phase1 database --manager-runtime "$MANAGER_RUNTIME" --out "$EVIDENCE/database.json"
python -m model_lab.audit_phase1 archive --release "$LAB_TMP/release" --inputs "$LAB_TMP/gw13-original-public-b-inputs.zip" \
  --companion "$LAB_TMP/companion" --release-metadata "$EVIDENCE/forecast-release.json" \
  --input-metadata "$EVIDENCE/input-release.json" --out "$EVIDENCE/archive.json"
```

De numeriske archivegenskabelser kan køres med de eksisterende MM-, PM- og TS-kommandoer i runbooken. Auditens ændringer er afgrænset til rapport, maskinlæsbar evidens og kode til isolerede forsøg.
