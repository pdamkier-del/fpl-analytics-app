# Formelcentreret Model Lab

Previewet bruger Model Labs eksisterende kildekatalog, frosne reference, arkivlæser og signerede beregningsmotor. Bygget med `LAB_DESIGN_PREVIEW=1` åbner det i **Modeller** med MM som udgangspunkt. De øvrige hovedområder er **Eksperimenter**, **Matematisk bibliotek** og **Forskningslogbog**. Det publiceres under `model-lab-preview/` med eget manifest. Kildebiblioteket og de eksisterende dybe links bevares i previewet.

## Arbejdsgang

1. Vælg MM, PM, TS eller samlet system. Brug det faste formelbånd og afhængighederne til venstre. Direkte afhængigheder kan foldes ud flere niveauer. Formler, kilder, tidslag, enheder og tilgængelige arkivværdier kommer fra det eksisterende katalog.
2. Brug **Matematisk adfærd** til en afgrænset lokal analyse. Vælg kamp og spiller, hvor analysen bruger kamptræk. **Statistisk kvalitet** åbner den eksisterende historiske evaluator med kilde- og udfaldsfiltre.
3. Vælg **Systemeffekt** eller overfør en godkendt ændring fra analysen. Brug forskeradgang og start en rigtig beregning. Workspace og Builder viser den signerede kandidat mod samme reference. Hypotesen følger med, når en godkendt kampkonfiguration tilpasses.
4. Gem modelversion og konklusion efter den signerede kørsel. **Forskningslogbog** kan genåbne posten og verificere resultatets identitet via Neon. Eksisterende batches, forskningsspørgsmål, signeret import og kildevisninger er tilgængelige gennem de eksisterende komponenter.

## Metoder og scope

| Perspektiv | Implementeret |
| --- | --- |
| MM · matematisk | De registrerede funktionaler `xmins`, `p60` og `p90` anvendt på den arkiverede minutfordeling. Flytning mellem kategorier bevarer massen og har eksakt retningsafledt. Den todimensionale visning anvender to destinationer med samme donor. Ugyldige celler ligger uden for massebegrænsningen. |
| PM · matematisk | Referencens gennemsnit og punktkomponenter fra kampens arkiv. Den kendte +1-fremmødeprøve bruger samme ordnede minut- og pointtræk. Forskellen er en diskret kontrast. Percentiler beskriver variationen mellem træk. |
| TS · matematisk | Den registrerede tidsvægt `rho^k`, det godkendte udtryksdomæne, analytisk afledt og elasticitet, hvor defineret. Den todimensionale visning behandler ugeoffset diskret. Den valgte vægt kan åbnes i Builder med samme reference og frosne shortlist. |
| Statistisk kvalitet | Originale førstegangsscorer, historisk rolleablation og sammenligning af styrker bruger de eksisterende udfald, filtre og scorer. Komplet historisk TS-afregning er et særskilt datakrav. |
| Systemeffekt | De godkendte MM-, PM-, MM+PM- og TS-interventioner bruger den eksisterende kø, runtime, signering og arkiv. Ny historisk oktoberreplay kræver den lokale motor. |

Morris, Sobol og optimering kan tilføjes som selvstændige analysemetoder med eksplicitte inputkontrakter og afprøvet afhængighedskontrol. Det fælles arbejdsrum kan genbruge deres visninger, når beregningsmetoderne er valideret.

## Byg og test

Byg fra den verificerede eksport med `LAB_DESIGN_PREVIEW=1`, et eksakt `LAB_SOURCE_REVISION` og den allerede godkendte `LAB_HOSTED_API`:

```sh
node model_lab/site/build.cjs "$CATALOGUE" "$SITE/model-lab-preview" "$ARCHIVE"
LAB_URL=http://127.0.0.1:18454/model-lab-preview/ node model_lab/site/test_formula.cjs
```

`test_formula.cjs` tester matematiske constraints, browsernavigation, valgte formler, sensitivitet, dataskift og layout ved 1440 og 390 px. `test_formula_hosted.cjs` tester den signerede browserkørsel og genåbning fra forskningslogbogen. Giv den en autoriseret testkonto via `LAB_HOSTED_TOKEN_FILE` uden for Git. `--read-only` genåbner en allerede gemt testpost. De fem oprindelige browsersuiter køres med previewflaget slået fra.

Pages-previewet skal bruge det senest succesfuldt publicerede grundlag. Det eksisterende overlay har en særskilt previewtilstand, der verificerer de seks produktionschecksums og det aktive Model Labs fulde manifest før kopiering. Den oprindelige pakke uden for previewstien bevares byte for byte.

## Verificeret designpublicering

Kilde `f294b9f5da187fdb013b60cf144c87e3286d189f`, aktiver `ea364e6ea18bdb40cfc09a1c4cdb09aa6c695652`, previewmanifest `63a9b06f57d7c76d015f8e44d9c1ede0be371ea77fd8d8ef0f9d6d3afd2534f5`. Alle 754 arkivfiler er byte-identiske med den aktive version. Overlayet bevarede 4.666 filer uden for previewet og genlæste det aktive Model Lab-manifest og de seks produktionschecksums. Formeltests bestod mod publiceringen ved 1440 og 390 px. Det faste formelbånd, fremhævet formelled og manglende side-overflow er også kontrolleret lokalt ved 320 px.

En ændring af startervarigheden til 47,375 fysiske minutter gik fra previewkandidaten til den eksisterende livekø. Browseren verificerede signaturen, gemte en testhypotese, modelversion og konklusion i Neon. En frisk mobilprofil genåbnede derefter det signerede resultat og seks-GW-planen på den publicerede previewadresse uden genberegning. [Preview](https://pdamkier-del.github.io/fpl-analytics-app/model-lab-preview/) · [Hosted MM-kørsel](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46954430862) · [Pages-kvittering](https://github.com/pdamkier-del/fpl-analytics-app/actions/runs/46955917848)
