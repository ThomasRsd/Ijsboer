# Ijsboer Tracker
Probleemstelling

De ijsboer ("Smulkarretje") rijdt rond met een mobiele ijskar en deelt zijn actuele locatie via een online trackingpagina.
Ik wilde vooraf een melding krijgen zodra hij bijna in de buurt komt, zodat ik op tijd klaarsta.

Hiervoor moest de actuele positie automatisch worden opgehaald en vergeleken met mijn eigen locatie.

Oplossing
De oplossing is een Python-script dat elke 5 minuten draait en de actuele coördinaten van de ijsboer ophaalt via de trackingpagina. Dit werkt als volgt:

Scraper met Selenium Wire
Een headless Chromium-browser opent de trackingpagina.

Met Selenium Wire worden de achtergrondaanvragen (objects.php) onderschept.
Uit de response worden de GPS-coördinaten (latitude/longitude) van de ijskar gehaald.

Afstand berekenen
Met behulp van geopy wordt de afstand in meters berekend tot mijn eigen vaste locatie.

Straatnaam bepalen
Via reverse geocoding (OpenStreetMap/Nominatim) wordt de straatnaam van de actuele locatie opgehaald.

Integratie met Domoticz

De afstand en de straatnaam worden naar Domoticz gestuurd, zodat ik deze kan gebruiken in mijn smart home systeem.
Op basis hiervan kan ik notificaties of automatiseringen instellen (bijvoorbeeld een melding zodra de ijsboer binnen 500 meter is).
