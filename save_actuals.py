"""Save what the weather actually was for every saved city, for the last few days.
Weather: Open-Meteo.com (CC BY 4.0, non-commercial free API). One API call per city per day."""
import json, pathlib, time, urllib.request, datetime

OUT = pathlib.Path('data')
VARS = ['temperature_2m_max', 'temperature_2m_min', 'precipitation_sum', 'snowfall_sum',
        'sunshine_duration', 'daylight_duration']
BATCH = 50
PAST_DAYS = 7    # re-fetching a week means a missed run heals itself

def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return json.loads(r.read())
        except OSError as e:          # timeouts and connection errors: wait and try again
            print('attempt', attempt + 1, 'failed:', e)
            time.sleep(30 * (attempt + 1))
    return None

def main():
    index = json.loads((OUT / 'index.json').read_text())
    (OUT / 'actuals').mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    for i in range(0, len(index), BATCH):
        chunk = index[i:i + BATCH]
        url = ('https://api.open-meteo.com/v1/forecast?latitude=' + ','.join(str(c['lat']) for c in chunk) +
               '&longitude=' + ','.join(str(c['lon']) for c in chunk) +
               f'&past_days={PAST_DAYS}&forecast_days=1&timezone=auto&daily=' + ','.join(VARS))
        res = get(url)
        if res is None:
            print('skipping a batch; the next daily run will cover it')
            continue
        res = res if isinstance(res, list) else [res]
        for city, r in zip(chunk, res):
            f = OUT / 'actuals' / f"{city['id']}.json"
            saved = json.loads(f.read_text()) if f.exists() else {}
            d = r['daily']
            for k, t in enumerate(d['time']):
                v = [d[name][k] for name in VARS]
                if t < today and None not in v:      # finished days only
                    saved[t] = [round(x, 1) for x in v]
            f.write_text(json.dumps(saved, separators=(',', ':'), sort_keys=True))
        print('saved actuals for', len(chunk), 'cities')

if __name__ == '__main__':
    main()
