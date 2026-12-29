#!/usr/bin/env python3
"""Riduce l'archivio pubblico giornaliero di adsb.lol ai soli voli degli A220 di ITA Airways.

Uso: estrai.py                       i giorni mancanti degli ultimi 14
     estrai.py 2026-12-01 2026-12-05 i giorni indicati, estremi compresi
"""
import datetime as dt
import gzip
import io
import json
import pathlib
import re
import sys
import tarfile
import time
import urllib.error
import urllib.request
import zlib

HERE = pathlib.Path(__file__).parent
OUT = HERE / "giorni"
RELEASES = "https://raw.githubusercontent.com/adsblol/globe_history_{year}/main/PREFERRED_RELEASES.txt"
TYPES = {"BCS1": "A220-100", "BCS3": "A220-300"}
CALLSIGN = re.compile(r"ITY(\d+[A-Z]?)")
PAUSE = 10 * 60  # silenzio dopo il quale il volo si considera finito
GAP = 90 * 60  # stesso numero di volo dopo una pausa piu' lunga: e' un altro volo
FIXES = json.loads((HERE / "correzioni.json").read_text())


class Parts(io.RawIOBase):
    """L'archivio e' diviso in piu' pezzi: li legge di seguito, senza salvarli."""

    def __init__(self, urls):
        self.urls, self.current = list(urls), None

    def readable(self):
        return True

    def readinto(self, buffer):
        while True:
            if self.current is None:
                if not self.urls:
                    return 0
                self.current = urllib.request.urlopen(self.urls.pop(0), timeout=120)
            data = self.current.read(len(buffer))
            if data:
                buffer[: len(data)] = data
                return len(data)
            self.current = None


def archive_urls(day, cache={}):
    if day.year not in cache:
        try:
            with urllib.request.urlopen(RELEASES.format(year=day.year), timeout=60) as r:
                cache[day.year] = r.read().decode().splitlines()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            cache[day.year] = []
    tag = f"/v{day:%Y.%m.%d}-"
    return next((line.strip().split(",") for line in cache[day.year] if tag in line), None)


def read_trace(raw):
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except (EOFError, zlib.error):
            return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def flights_of(trace, day):
    registration = trace.get("r", "")
    model = TYPES[trace["t"]]
    fix = FIXES.get(registration)
    if fix and f"{day}" >= fix["dal"]:
        registration, model = fix.get("marche", registration), fix.get("tipo", model)
    points = [(trace["timestamp"] + p[0], p[1], p[2], p[3], p[4]) for p in trace["trace"]]
    legs = {}
    for p in trace["trace"]:
        found = CALLSIGN.fullmatch(((p[8] if len(p) > 8 else None) or {}).get("flight", "").strip())
        if not found:
            continue
        at = trace["timestamp"] + p[0]
        spans = legs.setdefault(found[1], [])
        if not spans or at - spans[-1][1] > GAP:
            spans.append([at, at])
        spans[-1][1] = at
    for number, spans in legs.items():
        for first, last in spans:
            # In volo: quota numerica e velocita' da volo; ci si ferma alla prima pausa di 10 minuti
            up = down = None
            for at, lat, lon, feet, knots in points:
                if at < first or not isinstance(feet, (int, float)) or (knots is not None and knots < 60):
                    continue
                if at > last + PAUSE or (down and at - down[0] > PAUSE):
                    break
                down = [int(at), round(lat, 2), round(lon, 2), int(feet)]
                up = up or down
            if up:
                yield {"volo": number, "marche": registration, "tipo": model, "su": up, "giu": down}


def extract(day, urls):
    flights = []
    with tarfile.open(fileobj=io.BufferedReader(Parts(urls), 1 << 20), mode="r|") as tar:
        for member in tar:
            if "/trace_full_" not in member.name:
                continue
            # Aerei registrati in Irlanda (4c) e in Italia (3)
            if not member.name.split("trace_full_")[1].startswith(("4c", "3")):
                continue
            trace = read_trace(tar.extractfile(member).read())
            if trace and trace.get("r") and trace.get("t") in TYPES:
                flights += flights_of(trace, day)
    return sorted(flights, key=lambda f: (f["su"][0], f["volo"]))


def write_day(day, flights):
    lines = ",\n".join(json.dumps(f, separators=(",", ":")) for f in flights)
    (OUT / f"{day}.json").write_text(f'{{"giorno":"{day}","voli":[\n{lines}\n]}}\n')


def main():
    OUT.mkdir(exist_ok=True)
    today = dt.datetime.now(dt.timezone.utc).date()
    if len(sys.argv) > 1 and sys.argv[1]:
        first = dt.date.fromisoformat(sys.argv[1])
        last = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else first
        days = [first + dt.timedelta(i) for i in range((last - first).days + 1)]
    else:
        days = [today - dt.timedelta(i) for i in range(14, 0, -1)]
        days = [d for d in days if not (OUT / f"{d}.json").exists()]
    failed = 0
    for day in days:
        try:
            urls = archive_urls(day)
            if not urls:
                print(f"{day}: archivio non ancora pubblicato")
                continue
            start = time.time()
            flights = extract(day, urls)
            if not flights:
                print(f"{day}: nessun volo trovato, si riprova la prossima volta")
                continue
            write_day(day, flights)
            print(f"{day}: {len(flights)} voli in {time.time() - start:.0f} s", flush=True)
        except Exception as e:  # un giorno rovinato non deve fermare gli altri
            failed += 1
            print(f"{day}: non riuscito, {type(e).__name__}: {e}", flush=True)
    index = {}
    for f in sorted(OUT.glob("*.json")):
        index[f.stem] = len(json.loads(f.read_text())["voli"])
    (HERE / "indice.json").write_text(json.dumps(index, indent=1) + "\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
