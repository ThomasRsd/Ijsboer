#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import time
import json
import logging
from urllib.parse import quote
from io import BytesIO
import gzip

import requests
from geopy.distance import geodesic
from geopy.geocoders import Nominatim

# ---- Logging: alleen errors loggen ----
logging.basicConfig(
    filename='ijsboer_tracker.log',
    level=logging.ERROR,  # alleen ERROR en CRITICAL
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# ---- Config ----
TRACKING_URL = "https://portaallovetracking.com/iframe_6028053837_230120204740.php"
DOMOTICZ_IP = "10.0.xx.xx"
IDX_DISTANCE = 334
IDX_TEXT = 335
MY_LOCATION = (51.xxxxxxx, 4.xxxxxx)

# ---- Helpers ----
def _parse_response_body(raw_bytes: bytes) -> dict:
    """Probeer eerst direct JSON te parsen; als dat faalt, probeer gzip te decomprimeren en dan JSON."""
    try:
        # Selenium Wire met disable_encoding=True levert meestal al ongecomprimeerde bytes
        txt = raw_bytes.decode('utf-8')
        return json.loads(txt)
    except Exception:
        try:
            buf = BytesIO(raw_bytes)
            with gzip.GzipFile(fileobj=buf) as f:
                txt = f.read().decode('utf-8')
            return json.loads(txt)
        except Exception as e:
            logging.error(f"Response parsing failed (not json/not gzip): {e}")
            raise
def get_coordinates_from_tracking():
    """Laad de trackingpagina, onderschep objects.php en pak lat/lon (cron-proof)."""
    import os, time, json, logging, shutil, gzip
    from io import BytesIO
    try:
        from seleniumwire import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
    except Exception as e:
        logging.error(f"Selenium-wire import failed: {e}")
        return None

    # ---- locking om overlap te voorkomen ----
    lockdir = "/home/domoticz/tmp/ijsboer.lock"
    try:
        os.makedirs("/home/domoticz/tmp", exist_ok=True)
        os.mkdir(lockdir)  # faalt als hij al bestaat
    except FileExistsError:
        logging.error("Vorige run draait nog (lock aanwezig).")
        return None

    # Per-run, schrijfbare profielen & cache (voorkomt 'prefs file' errors)
    profile_dir = f"/home/domoticz/tmp/chrome-profile-{int(time.time())}"
    cache_dir   = "/home/domoticz/tmp/chrome-cache"
    os.makedirs(profile_dir, exist_ok=True)
    os.makedirs(cache_dir,   exist_ok=True)

    # Selenium-wire storage (in-memory requests, eigen metadata-pad)
    os.makedirs('/home/domoticz/.seleniumwire-storage/.seleniumwire', exist_ok=True)
    seleniumwire_options = {
        'storage_base_dir': '/home/domoticz/.seleniumwire-storage',
        'request_storage': 'memory',
        'disable_encoding': True,
    }

    # Binaries autodetect (Debian 13)
    chromium_bins = ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"]
    chromium_bin = next((p for p in chromium_bins if os.path.exists(p)), None)
    if not chromium_bin:
        logging.error("Chromium/Chrome binary niet gevonden. Installeer 'chromium'.")
        try: os.rmdir(lockdir)
        except: pass
        return None

    driver_candidates = ["/usr/lib/chromium/chromedriver", "/usr/bin/chromedriver"]
    chromedriver_path = next((p for p in driver_candidates if os.path.exists(p)), None)
    if not chromedriver_path:
        logging.error("chromedriver niet gevonden. Installeer 'chromium-driver'.")
        try: os.rmdir(lockdir)
        except: pass
        return None

    options = Options()
    options.binary_location = chromium_bin
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-crash-reporter")
    options.add_argument(f"--user-data-dir={profile_dir}")
    options.add_argument(f"--disk-cache-dir={cache_dir}")

    service = Service(chromedriver_path)

    from urllib.parse import urlparse
    def _parse_body(raw: bytes) -> dict:
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            try:
                with gzip.GzipFile(fileobj=BytesIO(raw)) as f:
                    return json.loads(f.read().decode("utf-8"))
            except Exception as e:
                logging.error(f"Response parsing failed: {e}")
                raise

    try:
        driver = webdriver.Chrome(service=service, options=options,
                                  seleniumwire_options=seleniumwire_options)
    except Exception as e:
        logging.error(f"Chrome webdriver start failed: {e}")
        try: os.rmdir(lockdir)
        except: pass
        # Ruim mislukte profielmap op
        try: shutil.rmtree(profile_dir, ignore_errors=True)
        except: pass
        return None

    try:
        driver.get(TRACKING_URL)
        time.sleep(5)

        for req in driver.requests:
            if req.response and "objects.php" in req.url:
                try:
                    data = _parse_body(req.response.body)
                    obj = next(iter(data["data"].values()))
                    loc = obj.get("location", [{}])[0]
                    lat, lon = loc.get("lat"), loc.get("lng")
                    if lat is not None and lon is not None:
                        return (lat, lon)
                except Exception as e:
                    logging.error(f"Parse-fout bij objects.php: {e}")

        logging.error("Geen objects.php response met locatie gevonden.")
        return None
    finally:
        # sluit browser en ruim op
        try: driver.quit()
        except: pass
        try: shutil.rmtree(profile_dir, ignore_errors=True)
        except: pass
        try: os.rmdir(lockdir)
        except: pass


def calculate_distance(lat, lon, target_lat=MY_LOCATION[0], target_lon=MY_LOCATION[1]):
    return geodesic((lat, lon), (target_lat, target_lon)).meters

def update_domoticz_distance(distance_m, domoticz_ip=DOMOTICZ_IP, idx=IDX_DISTANCE):
    url = f"http://{domoticz_ip}/json.htm?type=command&param=udevice&idx={idx}&nvalue=0&svalue={distance_m:.2f}"
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            logging.error(f"Domoticz distance update failed: HTTP {r.status_code}")
    except Exception as e:
        logging.error(f"Domoticz distance update exception: {e}")

def get_street_name(lat, lon, language='nl'):
    try:
        geolocator = Nominatim(user_agent="ijsboer-tracker")
        location = geolocator.reverse((lat, lon), language=language, timeout=10)
        if not location:
            return None
        address = location.raw.get('address', {})
        return address.get('road') or address.get('footway') or address.get('pedestrian')
    except Exception as e:
        logging.error(f"Reverse geocoding failed: {e}")
        return None

def update_domoticz_text(text_value, domoticz_ip=DOMOTICZ_IP, idx=IDX_TEXT):
    text_encoded = quote(text_value, safe='')
    url = f"http://{domoticz_ip}/json.htm?type=command&param=udevice&idx={idx}&nvalue=0&svalue={text_encoded}"
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            logging.error(f"Domoticz text update failed: HTTP {r.status_code}")
    except Exception as e:
        logging.error(f"Domoticz text update exception: {e}")

def main():
    coords = get_coordinates_from_tracking()
    if coords is None:
        # Alleen errors gelogd; bij handmatig draaien wil je toch wat zien:
        print("Kon locatie niet bepalen.")
        return

    lat, lon = coords
    print(f"Huidige locatie Smulkarretje: {lat}, {lon}")

    distance_m = calculate_distance(lat, lon)
    print(f"Afstand tot jouw locatie: {distance_m:.2f} meter")
    update_domoticz_distance(distance_m)

    street_name = get_street_name(lat, lon, language='nl')
    if street_name:
        print(f"Straatnaam: {street_name}")
        update_domoticz_text(street_name)
    else:
        print("Geen straatnaam gevonden.")
        update_domoticz_text("Onbekende straat")

if __name__ == "__main__":
    main()
