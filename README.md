# 🧾 IJsboer Tracker

## Probleemstelling
De ijsboer rijdt rond met een mobiele ijskar en deelt zijn actuele locatie via een online trackingpagina.  
Ik wilde vooraf een melding krijgen zodra hij bijna in de buurt komt, zodat ik op tijd klaarsta.  

Hiervoor moest de actuele positie automatisch worden opgehaald en vergeleken met mijn eigen locatie.  

## Oplossing
De oplossing is een Python-script dat elke 5 minuten draait en de actuele coördinaten van de ijsboer ophaalt via de trackingpagina. Dit werkt als volgt:

1. **Scraper met Selenium Wire**  
   - Een headless Chromium-browser opent de trackingpagina.  
   - Met Selenium Wire worden de achtergrondaanvragen (`objects.php`) onderschept.  
   - Uit de response worden de GPS-coördinaten (latitude/longitude) van de ijskar gehaald.  

2. **Afstand berekenen**  
   - Met behulp van `geopy` wordt de afstand in meters berekend tot mijn eigen vaste locatie.  

3. **Straatnaam bepalen**  
   - Via reverse geocoding (OpenStreetMap/Nominatim) wordt de straatnaam van de actuele locatie opgehaald.  

4. **Integratie met Domoticz**  
   - De afstand en de straatnaam worden naar Domoticz gestuurd, zodat ik deze kan gebruiken in mijn smart home systeem.  
   - Op basis hiervan kan ik notificaties of automatiseringen instellen (bijvoorbeeld een melding zodra de ijsboer binnen 500 meter is).  

---

## Voorbeeld Domoticz-sensoren
In Domoticz zijn hiervoor twee virtuele sensoren aangemaakt:

- **Afstand-sensor** (type: *Distance*)  
  Ontvangt de berekende afstand in meters tot de ijsboer.  

- **Tekstsensor** (type: *Text*)  
  Ontvangt de straatnaam waar de ijsboer zich bevindt.  

Voorbeeld van de update-URL’s die het script aanroept:
```
http://<domoticz-ip>/json.htm?type=command&param=udevice&idx=<IDX_DISTANCE>&nvalue=0&svalue=<afstand_in_meter>
http://<domoticz-ip>/json.htm?type=command&param=udevice&idx=<IDX_TEXT>&nvalue=0&svalue=<straatnaam>
```

---

## Voorbeeld cron-regel
Het script draait automatisch iedere 5 minuten via cron:

```cron
*/5 * * * * HOME=/home/domoticz TMPDIR=/home/domoticz/tmp PATH=/usr/local/bin:/usr/bin:/bin /usr/bin/python3 /home/domoticz/ijsboer.py >> /home/domoticz/ijsboer.log 2>&1
```

---

## Resultaat
Met dit script krijg ik automatisch inzicht in waar de ijsboer rijdt en kan ik vooraf een melding ontvangen zodra hij bijna in de buurt komt.
