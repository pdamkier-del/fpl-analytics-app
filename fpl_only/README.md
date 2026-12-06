# Selvstændig FPL-only-kæde

Eksperimentel, gratis kæde til snapshot-baseret GW15–20. Arbejdssporet ligger separat fra den avancerede produktionsreference. Ingen leverandør ud over officielle FPL-endpoints og ingen `ep_next`.

## Kørsel

Fra roden af repoet med den eksisterende Python-modelinstallation:

```sh
python -m fpl_only.capture --out /tmp/fpl-capture
PYTHONPATH=src:. python -m fpl_only.forecast \
  --bootstrap /tmp/fpl-capture/bootstrap.json \
  --fixtures /tmp/fpl-capture/fixtures.json \
  --round-dir /tmp/fpl-capture/pl \
  --cutoff "$(cat /tmp/fpl-capture/cutoff.txt)" \
  --out /tmp/fpl-forecast.json
```

Brug `--final-only` på forecast til at udelade foreløbige runder. Brug `--entry` ved capture til at hente offentlig holdhistorik i den private kørselsmappe. Planlægningsmodulet `python -m fpl_only.plan --help` accepterer den mappe, forecastet, bank i tiendedele millioner, antal FT, et eksakt antal førstehandler og rho. `--fh` angiver en runde med en midlertidig trup og uændret permanent bank og FT. Personligt input og output hører til i den private mappe.

## Kontrakter

- Capture kontrollerer deadline og uændret spillerstatus og priser ved slutkontrol. Preflight afviser manglende matchrækker og kræver 22 officielle starter pr. historisk PL-kamp i det understøttede format.
- MM bruger fem PL-runder med vægt (0,6^{age}) og separate start-, indhop- og fraværsscenarier. Det oprindelige eksponentielle minutgennemsnit er en separat kontrol. Betingede varigheder estimeres pr. hændelse. Holdsimuleringen trækker én målmand og en lovlig bred formation med 11 startere, op til fem parrede udskiftninger og præcis 990 normalspilsminutter for hvert hold. Keeperudskiftning, skades- og rødt-kort-afkortning og egentlig taktik er uden for normalspilsmodellen.
- FPL-tilgængelighed er knyttet til origin, og permanent utilgængelighed filtreres fra. Individuel ikke-PL-belastning er eksplicit ukendt. PL-klubbens tid mellem verificerede kickoffs rapporteres som diagnostik. Ingen ændring for hvile er estimeret på de små holdouts.
- PM genbruger den eksisterende joint-simulator med det separate minutinput. Den avancerede standardsti bruger stadig sit oprindelige minutinput. FPL-only bruger PL-målshistorik til krympede holdmål, FPL-xG/xA til spillerfordeling, redninger, defensive bidrag, kort og egne mål fra officielle historiske rækker. Teamets målmiddel inkluderer allerede straffemål. Separat proces for straffespark er udeladt, inklusive særskilte miss/save-point. Bonusberegningen er den eksisterende pointallokering med observerbare/simulerede BPS-hændelser uden den avancerede residualbaggrund. Det er en ufuldstændig BPS-approksimation. xG og målinput er angivet som sådanne.
- TS bruger den eksisterende beam search og kandidatgenerator. V3 bruger rho 0,60. PR66-tilgangen holder shortlisten på 0,60 og bruger 0,90 i rangeringen. Søgningen bruger eksisterende hurtigscoring. De valgte stier genscores med fælles PM-træk, lovlige autosubs og kaptajnafvikling. BB vurderes på de valgte stier. FH har en særskilt genoptimeret sti pr. relevant runde, med eksisterende midlertidig trupoptimering. Resultaterne er heuristiske.

## Validering og releasebeslutning

[Validation](validation.json) reproducerer de tre oplyste pilot-MAE og den parrede sammenligning på 668 rækker. Pilotpopulationsreglen kræver spillerobservation i alle fem historikrunder og i mål-runden. Den parrede GW14-population kræver desuden en avanceret GW14-prognose og komplet historik til alle tre lead-varianter. Officielle historikpayloads er aktuelt genhentede. De frosne bootstraps og kampkalendere verificeres med originalmanifest. Det præcise revisionstidspunkt for hvert historisk statfelt er ikke genskabt.

Navnet Minimal MM kunne ikke identificeres i den undersøgte repo-revision. Scoringen sammenligner derfor de eksponentielle varianter med den eksisterende simple appmodel fra `scripts/build_own_forecast.py`, markeret som sådan. De kronologiske færdigkæderekørsler bruger 120 simuleringer, frosne GW12- og GW13-cutoffs og afgrænsede populationer med både PM-scenarier og legacy-prognose. På GW14 med cutoff 30. november er GW13-udfald stadig fremtid og udeladt. Det forklarer, hvorfor den frosne GW14-replay ikke sammenligner med den efterfølgende pilot, der bruger historik gennem GW13. Leadtallene og de komplette datarækker står hver for sig.

Den nye constraintsbaserede MM havde 14,54, 15,25 og 15,90 minut-MAE i de tre frosne replays. Resultatet støtter endnu ikke en offentlig beslutningspreview som statistisk accepteret version. Der foreligger en lokalt beregnet GW15–20-diagnostik med 200 scenarier pr. kamp. Dens resultater er ikke produktion. Produktionsjob og deployment er uændret.

Målrettede tests: `PYTHONPATH=src:scripts:. python -m pytest -q fpl_only/test_contract.py tests/test_run_live_vfinal_joint_simulation.py tests/test_live_locked_ts_bridge.py`.
