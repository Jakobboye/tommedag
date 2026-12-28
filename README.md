# Follo Ren for Home Assistant

En uoffisiell integrasjon for tømmedatoer fra Follo Ren. Søk etter og velg adresse i Home Assistant. For hver adresse opprettes en datosensor per avfallstype og en kalender med tilgjengelige tømmedatoer. Flere adresser kan legges til hver for seg.

## Installasjon

**HACS:** Legg dette repositoriet til som et egendefinert repositorium av typen «Integration», installer Follo Ren og start Home Assistant på nytt. Repositoriet må være offentlig tilgjengelig på GitHub for at HACS skal kunne laste det ned.

**Manuelt:** Kopier `custom_components/folloren` til `config/custom_components/folloren` i Home Assistant, og start på nytt.

Gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon → Follo Ren**, søk etter adressen og velg riktig treff. Gjenta for flere adresser. Adresser uten registrerte tømmedatoer kan ikke legges til.

## Varsel kvelden før

Lag en automatisering med kalenderhendelse som utløser. Heldagshendelser starter ved midnatt i Home Assistants tidssone, så offset `-04:00:00` gir varsel kl. 20 dagen før. Bytt kalender-ID og varslingstjeneste til dine egne:

```yaml
alias: Varsel om tømming
mode: queued
triggers:
  - trigger: calendar
    entity_id: calendar.din_adresse_tommekalender
    event: start
    offset: "-04:00:00"
actions:
  - action: notify.mobile_app_din_telefon
    data:
      title: Tømming i morgen
      message: "{{ trigger.calendar_event.summary }} tømmes i morgen."
```

`queued` gjør at flere avfallstyper samme dag også kan varsles. Home Assistant leser kalenderutløsere normalt hvert 15. minutt; hendelser som legges til like før utløsertidspunktet, samt nedetid, kan gi uteblitt varsel.

## Datakilde og begrensninger

Integrasjonen bruker samme offentlige oppslagsmåte som [Follo Rens nettside](https://folloren.no/hjemme/nar-blir-avfallet-tomt/): Webatlas for adressesøk og Norkarts Min Renovasjon via nettstedets proxy for tømmedatoer. Adressesøket og den valgte adressen sendes til disse eksterne tjenestene. Løsningen er ikke tilknyttet Follo Ren eller Norkart og er avhengig av et grensesnitt uten kjent stabilitetsgaranti. Bruk er underlagt tjenestenes vilkår.

Alle avfallstyper som returneres for adressen vises, også typer som nettsiden selv filtrerer bort. Planlagt oppdatering skjer én gang per døgn per adresse. Oppsett, omstart, manuell oppdatering og nye forsøk ved feil kan føre til flere oppslag. Oppsett validerer først adressen og henter deretter data på nytt når integrasjonen starter. Adressesøk utføres separat. Hvert oppslag kan bestå av flere HTTP-forespørsler. Kun datoer tjenesten faktisk returnerer vises; tilgjengelig fremtidshorisont kan variere. Ved feil blir entitetene utilgjengelige, slik at gamle datoer ikke fremstår som oppdaterte. Selv ved normal drift er dette ikke en garanti for at et varsel blir sendt eller at leverandørens plan ikke endres.

## Utvikling

Installer testavhengighetene i et separat Python-miljø med `pip install -e ".[test]"`, og kjør `pytest`. Testene bruker testdobler for Home Assistant og kan ikke erstatte utprøving i en kompatibel Home Assistant-instans.
