# FPL Model Lab — masterplan v0.5

Opdateret 2026-12-01. Model Lab deler bibliotek, scenariearkiver og kompatible operatorer mellem den offentlige side og den private lokale beregningsmotor.

## Vision og afgrænsning
Ét matematisk framework, to brugerflader: eksisterende FPL Analytics til spillet og separat Model Lab til forskning. Produktionsmodeller og præregistrerede observationer forbliver frosne. Fortsat forskning er ønsket, men ingen matematisk optimering under kortlægning og strukturel etablering. Registrér spørgsmål i backlog uden at undersøge dem nu. Genbrug eksisterende kode, data, PR44/45/C1/66 og ældre app/model-lab.html, efter audit af deres faktiske anvendelighed.

## Matematiske niveauer
0. Rå observationer og kilder.
1. Fundamentale variable og entiteter (spiller, klub, kamp, manager, sæson).
2. Afledte funktioner og estimater.
3. Statistiske komponenter og fælles scenarier.
4. Versionerede operatorer (MM B, PM vFinal, TS v3/v4.1; senere andre).
5. Kompositioner med eksplicitte afhængigheder og konfiguration.
6. Evaluering og forsøg.

En variabel klassificeres langs separate akser: entitetsniveau, tidsafhængighed, oprindelse, matematisk type, enhed, informations-cutoff og afhængigheder. Konstante/stykvist konstante/dynamiske er ikke alternativer til observerede/estimerede/stokastiske. Funktionel afhængighed og statistisk uafhængighed er forskellige; ingen antagelse om uafhængighed uden evidens. Delte input mellem MM og PM er tilladt; bevar betingede og fælles fordelinger. Afhængighedsmatricen skelner direkte, indirekte, ingen og ukendt.

## Placering og datakontrakter
- GitHub: autoritativ versionsstyret metadata/definitioner, matematik, kildekode, operator- og kompositionsmanifester, forskningslog. Brug eksisterende registre før nye formater. Start med lille maskinlæsbart katalog (JSON/YAML), ikke et nyt stort fysisk datalager.
- GitHub Releases: eksisterende checksummede originale offentlige snapshots, store scenarier og historiske data. Referér frem for at duplikere.
- Neon: private holdtilstande, kørsels-/forsøgsmetadata, beslutninger, resultater og referencer; fase 1 har dokumenteret persistens og adgangskontrol på Render. PR66 afventer sine særskilte aktiveringskrav. Ingen credentials eller private payloads i statisk app.
- Pages: separat Model Lab-indgang, først læseadgang til genereret offentlig katalogeksport. Ingen databaseforbindelsesstreng i browser. Private visninger kun via autentificeret backend.
- Model Engine: genbrug eksisterende Python-runtime med kontraktadaptere, ingen ændring af matematik. Offline/lokale eller CI-jobs til tunge offentlige forsøg; Render gratis bruges primært til eksisterende managerberegning og begrænsede godkendte jobs, ikke ukontrolleret kandidatsøgning.

Katalogpost: stabilt ID, navn, matematisk definition, enhed, entitet, dtype/shape, tids- og oprindelsestype, datakilde, beregningsfunktion, commit og fil/linje, input-ID'er, forbrugere, cutoff-regel, missing-data/fallback, parametre og status (verificeret/ukendt/historisk). Funktioner og komponenter får input/output-kontrakter og kildehenvisning. Kompositionsmanifest låser operatorversioner, kodehash, parametre, inputhash, seed/scenarieidentitet og runtime. Valider graf mod ukendte referencer, cykler og inkompatible enheder/identiteter. Eventuel feedback over tid skal være eksplicit lagget.

## Model Lab brugerflade
1. Data Explorer: spiller/klub/kamp, tidsserier og proveniens.
2. Variabler: søg/filter, definition, værdier ved kendt cutoff, afhængigheder, forbrugere.
3. Funktioner/komponenter: formler, parametre, input/output, kilde.
4. Operatorer: klik gennem MM/PM/TS til deres komponenter; sammenlign versioner.
5. Model Builder: vælg kompatible operatorer, valider, gem manifest; ændringer er eksperimentelle.
6. Experiment Lab: historiske/prospektive forsøg, kontrol, metrics, datadækning, runtime, resultater og negative resultater.
7. Forskningslog: spørgsmål, hypoteser, status og evidens; ingen automatisk promotion.
Generér katalogvisninger fra autoritative metadata. Vis manglende data som ukendt. Brug desktop og mobil; matematik læsbar i LaTeX. Første release er læsbar, ikke en vilkårlig kodeeditor. Senere nye funktioner via reviewet kode og registrering, evt. begrænset formelbygger, aldrig eval af vilkårlig browserkode på live backend.

## Faser og acceptkriterier
| Fase | Leverance | Gate |
|---|---|---|
| 1 | Neon, privat persistence og eksisterende PR66 trial prerequisites | Sikker recovery efter restart, ingen offentlig privat data, frosset trial og separate beslutninger/udfald |
| 2 | Den faktisk aktive MM-kæde og dens upstream data | Kildepinnet katalog, dækningsgrad og ukendte, direkte og indirekte afhængigheder med tidslag |
| 3 | Maskinlæsbart katalog + statisk Model Lab v1 | Søgning/filter, variable/funktioner/komponenter og operatorvisning fra samme metadata, validerede links, desktop/mobil |
| 4 | Minimal offline MM-adapter, kompositionsmanifest og originalinput-test | Samme låste stage-, input- og scenarieidentiteter. Sammenlign frossen runner og adapter før read-only publicering |
| 5 | Numerisk parity og Model Engine | Samme arkiverede inputs og fælles draws, samme MM/PM outputs, TS path/lineup/hits/chips inden for eksplicitte tolerancer; regressions og runtime |
| 6 | Model Builder og Experiment Lab | Isoleret kørsel, ressourcebudget, reproducérbare manifester, genfinding af resultater, ingen produktionsændring |
| 7 | Løbende forskning | Præregistrer hypoteser, test enkeltkomponent mod kontrol, holdout/prospektiv data, rapportér usikkerhed, separat releasegodkendelse |

Fase 2 kan ske parallelt med fase 1, men ingen databaseafhængig publicering eller ændring af live pipeline før nødvendige gates. Fase 3 read-only kan også bygges uafhængigt af Neon for offentlige metadata. Ingen krav om at flytte alle spillerdata. Fase 4-5 skal først demonstrere parity i isoleret miljø. Bevar igangværende evaluering og 16-GW protokol.

## Skøn (planlægningsbudget, ikke løfte)
Audit/katalog 3–6 fokuserede arbejdssessioner; read-only UI 2–4; adaptere/parity 3–6; modelbygger og eksperimenter 4–8. Samlet ca. 12–24 fokuserede sessioner eksklusive Neon og større uventede dataproblemer. Første brugbare katalog kan komme efter 5–10 sessioner. Prioritér små afsluttede leverancer. ChatGPT: audit, dokumentation, metadata og UI-skitser; Codex: sammenhængende runtime-implementering, numeriske tests og deployment, én afgrænset opgave ad gangen. Ingen nye hostingudgifter i MVP; genvurder kun ved målt kapacitetsproblem.

## Oprindeligt startpunkt for auditten
Auditér én faktisk aktiv MM-vej fra rådata til output med pinned source, kortlæg variable, funktioner, komponenter, parametre og direkte/indirekte forbrugere. Dokumentér kildedækning, ikke spekulative værdier. Brug fixture_input.py, current_b_features.py, b_chain_contract.py og faktisk workflow/importkæde som startpunkter, ikke som bevis for hele runtime. Fortsæt derefter PM og TS. Forskningsspørgsmål om redundans, følsomhed, statistisk uafhængighed og overlap parkeres til fase 7. Denne masterplan er ikke et mandat til at implementere alt på én gang.

## Fase 2–4 leverance

MM har 267 katalogposter i 26 grupper, 16 stadier, klassificerede funktions- og variabelidentiteter samt et kompositionsmanifest for den verificerede GW13-udgivelse. Genberegningen starter fra de autentiske, arkiverede PR9-input og bevarer den fulde modelidentitet gennem taktisk opstilling, målmandsskift og shared PM-scenarier. Fase 5 kan udvide til rådata-rebuild og operatorer for PM og TS efter eksisterende release- og evidenskrav. Forskningsloggens spørgsmål er fortsat uundersøgte. [Dokumentation og reproduktion](model_lab/README.md)


## PM og fælles matematik

Det fælles bibliotek ejer identiske identiteter, observationer og matematiske funktioner én gang. MM- og PM-katalogerne refererer til dem. Upstream rolle-q anvendes i begge modeller. Den endelige taktiske B-fordeling, de betingede cameo-sandsynligheder og den oprindelige PM-kontroleksponering har selvstændige identiteter. Feltgrafen kan følge et PM-pointscenarie gennem den fælles MM-tidslinje til kilder og funktioner.

Den frosne adapter omslutter den originale hændelses- og pointkernel og beholder samme fixture-RNG, rækkefølge og træk. Den permanente GW13–18-inputudgivelse, den originale prognose og kompositionsmanifestet fastlåser data og parametre. PM-replayet starter ved de arkiverede upstream komponenter. Fase 5 forbinder de originale delmodeller med den dokumenterede B-manager. En fuld rådata-genberegning kræver fortsat de oprindelige kildesnapshots. De aktive model-, chip- og forsøgsprotokoller bevares under forskningsarbejdet. [Reproduktion og resultater](model_lab/README.md)

## Fase 5 og den samlede kæde

Den versionsstyrede komposition forbinder den frosne MM-tidslinje med PM's fælles kamptræk, ugentlig aggregering, den aktive B-scorer og TS' anbefalede første handling. Den binder originalt forecast, cutoff, kampens scenarieindeks, snapshotpriser, managerstart, solverparametre og begge chipfri vægtarme. Chipvurdering og senere pointafregning har egne kontrakter. 221 TS-opslag indgår i det samlede bibliotek med 729 entydige definitioner, 82 fælles definitioner og 2.295 direkte afhængigheder. [Komposition](model_lab/ts/composition-gw13.json) · [Operatorer](model_lab/ts/operator.json)

Numerisk ækvivalens er demonstreret for begge seks-GW-arme, fælles scenariescoring, økonomiske overgange, FH, WC, BB, WC/BB og koordinator uden TC-input. TC v2 har en selvstændig datagrænse og kan kun genvalideres mod en original kvittering for hele halvåret. Prospektive udfald og beslutninger følger den eksisterende autoriserede observation med separat state pr. arm. Ingen modelændring er afledt af replayet. [Reproduktion](model_lab/README.md) · [Prospektiv protokol](https://github.com/pdamkier-del/fpl-analytics-app/pull/66)

Model Builder og Experiment Lab forbliver en særskilt fase. Den kan genbruge feltgraf, operatorkontrakter, versionschecksums, owner-isoleret Neon og den offentlige kompositionsoversigt. Forskningsloggen har åbne spørgsmål om autosubs, vurdering af bank/FT og MILP-forslagets betydning for chips. [Forskningslog](model_lab/ts/catalog.json)

## Fase 1C og overgangen til Model Builder

Den verificerede offline sti forbinder tre versionerede trin, et originalt forecast og én syntetisk starttilstand. En første Builder kan genbruge dispatcheren, vise de understøttede parametre og registrere komplette kørsler i det afgrænsede Lab-register. Den bredere kompositionsgraf kræver selvstændigt validerede porte for de næste udskiftelige operatorer og semantisk evidens for den berørte kæde. Brug af private live-data kræver særskilt autoriseret registertest. TC's oprindelige beregning kræver de manglende full-half-samples til samme cutoff. [Afgørelse, prioriteter og reproduktion](model_lab/PHASE_1_AUDIT.md#fase-1c--matematisk-kontrol-og-isoleret-eksekvering) · [Felt-, kant- og portstatus](model_lab/PHASE_1C_AUDIT.json)

## Mathematical Library og Model Explorer

Biblioteket indekserer de samme versionsstyrede definitioner til begge retninger af grafen, målrettede fagbiblioteker, globale opslag, beregningsstadier og arkiverede målepunkter. Data Explorer renser og opdeler den kontrollerede originalarkivkapsel pr. kamp og spiller. Numeriske spor viser arkivinput, operation og output, når de identificerede mellemprodukter findes. Denne visning giver Model Builder, Response Lab og Experiment Lab en fælles kilde til stabile IDs, proveniens og godkendelsesstatus. [Katalog, data og reproduktion](model_lab/README.md#byg-og-test-mathematical-library-og-model-explorer)

De publicerede profiler bruger det verificerede GW13–18-vindue. Nye kilder kan udstilles som versionsstyrede projektioner med egen dækningsprofil og checksums. De næste eksekverbare flader følger fortsat auditens godkendte port- og dataafgrænsning. [Fase 1C](model_lab/PHASE_1C_AUDIT.json)

Den fælles Explorer er publiceret på den eksisterende Pages-adresse. Det isolerede Pages-job og browserens acceptforløb dækker både katalognavigation, arkivprofiler, prognosespor og eksisterende produktionschecksums. [Model Lab](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/) · [Publiceringskørsel](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46494442837)

## Interactive Model Workspace

Den første interaktive arbejdsgang anvender den låste GW13–18-reference og én godkendt ændring ad gangen. Eksisterende MM-, PM- og TS-operatorer leverer verificerede svar fra lokale processer. Det samme bibliotek viser reference, runidentitet, marginale fordelinger og konsekvenser for spillerprognoser og den syntetiske, chipfri seks-GW-plan. En TS-ændring genbruger kamp- og ugeartefakter inden for samme dispatcher. Browseren kan læse publicerede kørsler og importere en lokalt signeret kørsel. [Arbejdsgange, målinger og reproduktion](docs/model-lab/WORKSPACE.md)

Den historiske evaluering genbruger originale prognoser og endelige udfald fra GW8–11. Scorerne kan udforskes på frosne spiller-, klub-, positions-, rolle- og GW-udsnit. De målte udfald gælder de historiske originalprognoser. Hypotetiske GW13–18-interventioner har deres egne numeriske kvitteringer. Den præregistrerede observation og produktionen fortsætter med deres eksisterende protokoller. [Historisk evaluering](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/evaluation/)

Næste integration for en ny parameterfamilie kræver en selvstændig, versionsstyret port og verifikation af dens dataflow, skala, historiske tilgængelighed og referenceparitet. Det operative scope er stadig den godkendte tretrinskæde med en syntetisk starttilstand. [Fase 1C og revisionsgrænser](model_lab/PHASE_1C_AUDIT.json)

## Historical Engine

Oktober-B-kapslerne GW6–8 giver en separat historisk replayport med eksakt arkivparitet og fælles scoreudsnit. En fast, versionsstyret kontrol af fælles rolletildeling demonstrerer begge arme på samme oplysningstidspunkt og labelrevision. Den eksisterende browserside viser originalerne og den retrospektive genberegning som hver sin prognoseserie. Dækningsmatricen dokumenterer forecastvinduer GW8–13 og de manglende felter for rullende TS. [Kilder, resultater og reproduktion](docs/model-lab/HISTORICAL_ENGINE.md)

## Mathematical Builder

Builder registrerer et udskiftningspunkt for TS-horisontens dimensionsløse vægte og et versionsstyret MM-udskiftningspunkt for historisk fælles rolletildeling. TS genbruger de fastlåste kamp- og ugeartefakter, den originale shortlist og den eksisterende planner. MM genbruger oktoberkapslerne og scorer begge modeller med samme frosne spiller–kamp-udfald. Brugerens funktionsversioner gemmes lokalt i browseren. Tunge beregninger bruger samme isolerede lokale dispatchere og vises efter verificeret, signeret import. Yderligere udskiftningspunkter kræver egne datakontrakter og reproduktionsbevis. Experiment Lab har sin egen senere leverance. [Kontrakter, resultater og grænser](docs/model-lab/MATHEMATICAL_BUILDER.md)

## Experiment Lab og forskningslog

Experiment Lab fastlåser de godkendte TS- og MM-konfigurationer med reference, data, mål og budget før eksekvering. To verificerede serier viser transferrespons i GW13–18 og historisk udviklingsdiagnostik for rolletildeling i GW6–8. Forsøg og alle statusovergange bevares lokalt, og de signerede resultater kan genåbnes i browseren. Den fælles sammenligning bruger samme officielle udfald pr. spiller–kamp. Ablation, følsomhed og betingelser for usikkerhedsintervaller kommer fra samme evalueringskontrakt. Den næste samlede validering starter fra den dokumenterede A1–A12-matrix. [Forsøgsresultater, afgrænsning og reproduktion](docs/model-lab/EXPERIMENT_LAB.md)

## Fase 6 og releasegodkendelse

Issue #87 styrer releasearbejdet. Browser, API og CLI anvender samme dispatcher, protokoller og signerede resultater. Identiske stagekontrakter kan genbruges på tværs af beregninger. Den offentlige Pages-side giver adgang til arkiverede resultater og matematiske værktøjer. Forskere kan logge ind og køre de godkendte Workspace-interventioner, TS-formler og TS-batches via den eksisterende Render-service og Actions-worker. Neon gemmer forskningsresultater under separate ejere. En frisk mobilprofil har genåbnet en signeret beregning, en modelversion og en konklusion efter Render-genstart. Ny historisk oktoberreplay bruger den lokale motor. [Offentligt Model Lab](https://pdamkier-del.github.io/fpl-analytics-app/model-lab/) · [Pages-kvittering](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46929881032)

Brug releasejournalen til PASS, PARTIAL, FAIL og BLOCKED pr. kriterium, reproduktionskommandoer og arbejdsrækkefølge. Nye releases følger fastfrysning 15. december, uafhængig accept 16.–18. december og deadline 19. december 2026. Evidensen skal dække både den faktisk publicerede revision og nye numeriske kørsler. [Releaseaudit, onboarding og næste opgave](docs/model-lab/RELEASE_READINESS.md) · [Issue #87](https://github.com/pdamkier-del/fpl-analytics-app/issues/87)

## Formelcentreret designpreview

MM, PM, TS og samlet system deler nu et arbejdsrum med fast formelbånd, rekursive afhængigheder og tre analytiske perspektiver. En afgrænset lokal analyse kan åbne den understøttede modelændring med samme reference. En ny hosted MM-kørsel blev signeret, gemt med modelversion og konklusion og genåbnet med sin seks-GW-plan i en frisk mobilprofil på den separate designpublicering. Previewet afventer designgodkendelse. [Åbn preview](https://pdamkier-del.github.io/fpl-analytics-app/model-lab-preview/) · [Metoder og reproduktion](docs/model-lab/FORMULA_WORKSPACE.md)

## Data Laboratory og Minimal MM

Det separate formelpreview registrerer fem verificerede sæsoner, klassificerer kilder og mangler pr. variabel og beregner forskningskandidater A–D på identiske udfald. Browseren og CLI deler beregningskode. Forskningslogbogen genbruger den private, ejerisolerede lagerkontrakt. De signerede hosted operatorer har deres eksisterende releaseforløb. Frossen MM er fortsat reference. Fremtidige GWs og bedre historiske tilgængeligheds-/eksponeringsdata er de næste videnskabelige forudsætninger. [Dataaudit, metode og reproduktion](docs/model-lab/DATA_LABORATORY.md)
