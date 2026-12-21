"""Save weather odds for the world's biggest cities, a few per run.
City list: GeoNames (CC BY 4.0). Weather: Open-Meteo.com (CC BY 4.0, non-commercial free API)."""
import io, json, math, pathlib, time, urllib.error, urllib.request, zipfile

PER_RUN = 6      # two runs a day = 12 cities, about 9,400 of the 10,000 daily calls
CALLS_PER_CITY = 780   # 30 years of history
DAILY_BUDGET = 9500    # stay under Open-Meteo's 10,000 a day; save_actuals.py uses 1 call per saved city
PAUSE = 80       # seconds between cities, for the per-minute limit
OUT = pathlib.Path('data')
VARS = ('temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,'
        'sunshine_duration,daylight_duration')

def get(url):
    with urllib.request.urlopen(url, timeout=90) as r:
        return r.read()

def fetch_daily(url, attempts=4):
    """Fetch one city's history. Temporary server errors (5xx) and network errors are retried
    after a wait; returns None if it still fails. A 429 (limit reached) is raised straight away."""
    for attempt in range(attempts):
        try:
            return json.loads(get(url))['daily']
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise
            err = e
        except OSError as e:
            err = e
        print('attempt', attempt + 1, 'failed:', err)
        if attempt < attempts - 1:
            time.sleep(30 * (attempt + 1))
    return None

def biggest_cities():
    z = zipfile.ZipFile(io.BytesIO(get('https://download.geonames.org/export/dump/cities15000.zip')))
    rows = [l.split('\t') for l in z.read('cities15000.txt').decode().splitlines()]
    rows = [r for r in rows if r[7] != 'PPLX']   # skip districts inside cities
    rows.sort(key=lambda r: int(r[14] or 0), reverse=True)
    return [dict(id=r[0], name=r[1], lat=float(r[4]), lon=float(r[5]), country=r[8]) for r in rows]

def rnd(x):
    return math.floor(x + 0.5)

def odds(daily):
    """For each calendar day: [years, sunny %, sun hours, wet %, snow %, high, low]."""
    days = {}
    keys = VARS.split(',')
    for i, t in enumerate(daily['time']):
        v = [daily[k][i] for k in keys]
        if None not in v:
            days.setdefault(t[5:], []).append(v)
    out = {}
    for day, rows in days.items():
        hi, lo, rain, snow, sun, light = zip(*rows)
        n = len(rows)
        pct = lambda c: rnd(100 * c / n)
        out[day] = [n,
                    pct(sum(l > 0 and s >= l / 2 for s, l in zip(sun, light))),
                    rnd(sum(sun) / n / 360) / 10,
                    pct(sum(p >= 1 for p in rain)),
                    pct(sum(s > 0 for s in snow)),
                    rnd(sum(hi) / n), rnd(sum(lo) / n)]
    return out

def main():
    (OUT / 'stats').mkdir(parents=True, exist_ok=True)
    index_file = OUT / 'index.json'
    index = json.loads(index_file.read_text()) if index_file.exists() else []
    done = {c['id'] for c in index}
    saved = 0
    per_run = max(0, min(PER_RUN, (DAILY_BUDGET - len(index)) // (2 * CALLS_PER_CITY)))
    print('saving up to', per_run, 'cities this run')
    for city in biggest_cities():
        if saved >= per_run:
            break
        if city['id'] in done:
            continue
        if saved:
            time.sleep(PAUSE)
        url = ('https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}'
               '&start_date=1996-01-01&end_date=2025-12-31&timezone=auto&daily=').format(**city) + VARS
        try:
            daily = fetch_daily(url)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print('Limit reached, carrying on next run')
                break
            raise
        if daily is None:
            print('Open-Meteo is having trouble, carrying on next run')
            break
        (OUT / 'stats' / f"{city['id']}.json").write_text(json.dumps(odds(daily), separators=(',', ':')))
        index.append(city)
        index_file.write_text(json.dumps(index, ensure_ascii=False))
        saved += 1
        print('saved', city['name'], city['country'])

if __name__ == '__main__':
    main()
