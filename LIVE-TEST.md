# Live-test av Follo Ren-integrasjonen

Dette dokumentet kan gis til assistenten i den andre VS Code-instansen. Målet er å teste den faktiske integrasjonen i Home Assistant, ikke bare testene med testdobler.

## Status og forutsetninger

- Integrasjonen finnes i `custom_components/folloren`. Lokale tester har bestått, men oppsett, entiteter og varsling er ikke verifisert i en virkelig Home Assistant-instans.
- Filene er foreløpig ikke committet i Git. En ny klone eller HACS-installasjon inneholder dem ikke automatisk. Overfør den gjeldende mappen, eller sørg for at den andre VS Code-instansen har tilgang til de samme filene. Bruk ikke HACS før endringene er publisert.
- Bruk helst en testinstans av Home Assistant. Noter Home Assistant-versjon, tidssone og hvordan instansens konfigurasjonsmappe er tilgjengelig. Installasjon og omstart påvirker instansen: avklar dette med eieren først.
- Kopier hele `custom_components/folloren`, inkludert `translations` og `brand`, til `<Home Assistant-konfigurasjonsmappe>/custom_components/folloren`. Ikke kopier `__pycache__`. Dersom det allerede finnes en mappe med samme navn, ikke overskriv den uten å avklare og ta vare på den eksisterende versjonen.
- Ikke del private adresser, personlige varslingstjenester, tokens, appnøkler eller ufiltrerte logger. Velg en offentlig testadresse eller en privat adresse som eieren uttrykkelig har godkjent. Adresseoppslaget sender adressen til eksterne tjenester.

## Gjennomføring

1. **Installer og start på nytt.** Bekreft at `manifest.json` ligger direkte i `custom_components/folloren` i Home Assistants konfigurasjonsmappe. Start Home Assistant på nytt gjennom grensesnittet, og kontroller logger for feil ved innlasting.
2. **Legg til adressen.** Gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon → Follo Ren**. Søk, velg riktig adressetreff og fullfør oppsettet. Kontroller at ingen manuell API-nøkkel kreves.
3. **Kontroller data.** Finn enheten og kontroller at den har datosensorer for avfallstypene som er knyttet til adressen, og én kalender. Sammenlign neste dato per relevant avfallstype med [Follo Rens nettside](https://folloren.no/hjemme/nar-blir-avfallet-tomt/) for samme adresse. Kontroller også kommende datoer i kalenderen. Nettsiden filtrerer bort enkelte avfallstyper; integrasjonen viser alle som API-et returnerer, så ekstra typer alene er ikke en feil.
4. **Kontroller duplikater og flere adresser.** Forsøk å legge til samme adresse på nytt og bekreft at den avvises som allerede konfigurert. Dersom en annen godkjent adresse er tilgjengelig, legg den til og kontroller at den har egne sensorer og egen kalender. Noter ellers at denne delen ikke ble testet.
5. **Kontroller kalender og varsling.** Følg varseleksempelet i [README](README.md), med den faktiske kalender-ID-en og en varslingstjeneste eieren velger. Kontroller at kalenderhendelsene er heldagshendelser og at tidspunktet for varselet stemmer med Home Assistants tidssone. Hvis det ikke er praktisk å vente til kvelden før en faktisk tømming, noter at faktisk kalenderutløst varsel ikke er verifisert; en manuelt kjørt automatisering tester handlingen, men ikke kalenderutløseren. Home Assistant leser kalenderutløsere normalt hvert 15. minutt, og samtidige hendelser bør håndteres med `queued` eller `parallel`.
6. **Kontroller feil uten å forstyrre andre.** Prøv et adressesøk som ikke gir treff, og kontroller forståelig feilmelding. Test eventuelt tjenesteavbrudd og gjenoppretting bare i et isolert testmiljø, uten å blokkere nettverk for andre tjenester eller brukere: etter en mislykket oppdatering skal entitetene være utilgjengelige, og etter en vellykket oppdatering tilgjengelige igjen. Hvis dette ikke lar seg gjøre trygt, noter at det ikke er testet.
7. **Rydd opp.** Fjern eventuelle testautomatiseringer og testoppsett som ble opprettet. Fjern ikke eksisterende oppsett eller filer uten eierens godkjenning.

Follo Rens offentlig oppgitte besøksadresse, **Kveldroveien 4, Ås**, kan brukes som offentlig eksempel. Et tidligere direkte API-oppslag ga bedriftsfraksjoner og tømmedatoer, men nettsiden filtrerer bort slike fraksjoner. Det er derfor ikke en egnet adresse for å sammenligne alle datoene med nettstedets visning. Bruk en godkjent adresse med synlige tømmedager på nettsiden for den sammenligningen.

## Rapporter resultatet

Oppgi for hvert punkt over **bestått**, **feilet** eller **ikke testet**, samt Home Assistant-versjon og eventuelle relevante, anonymiserte feilmeldinger. Oppgi hvilke avfallstyper og datoer som avviker uten å oppgi privat adresse. Skille mellom faktisk mottatt kalenderutløst varsel og kun manuell test av varslingshandlingen.

Hvis noe feiler, noter stegene for å gjenskape feilen og hvor i oppsettet den oppstod. Ikke legg inn hemmeligheter eller komplette API-responser i rapporten.

## Forslag til oppdrag i den andre VS Code-instansen

> Les `LIVE-TEST.md` og hjelp meg å teste Follo Ren-integrasjonen i Home Assistant etter instruksjonene. Kontroller først hvilken instans og konfigurasjonsmappe som brukes. Ikke overskriv eksisterende integrasjoner eller start Home Assistant på nytt uten min godkjenning. Rapporter faktiske resultater og hva som ikke ble testet, og anonymiser private opplysninger.
