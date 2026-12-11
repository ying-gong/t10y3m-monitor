"""
美债10Y-3M利差仪表盘 — 数据刷新 + HTML 重新生成
用于 GitHub Actions 定时任务，每次运行都会拉取最新数据并内嵌到 HTML 中。
"""
import json, urllib.request, os, time, re

BASE = os.path.dirname(os.path.abspath(__file__))
RANGES = {'3mo': '3mo', '1y': '1y', '5y': '5y', '10y': '10y', 'max': 'max'}

def fetch(symbol, rng):
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range={rng}'
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json'
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
            result = data['chart']['result'][0]
            timestamps = result['timestamp']
            closes = result['indicators']['quote'][0]['close']
            valid = [(t, round(c, 4)) for t, c in zip(timestamps, closes) if c is not None]
            time.sleep(1.5)  # Rate-limit: pause between successful calls
            return valid
        except Exception as e:
            wait = 3 * (attempt + 1)
            print(f'  Retry {attempt+1}: {e}, waiting {wait}s')
            time.sleep(wait)
    raise Exception(f'Failed to fetch {symbol} {rng}')

def fetch_shiller_pe():
    """Fetch Shiller PE data from multpl.com (primary, monthly data since 1871)"""
    import re, datetime
    all_rows = []
    for page in range(1, 10):
        url = f'https://www.multpl.com/shiller-pe/table/by-month?page={page}'
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html'
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                html = resp.read().decode('utf-8')
        except Exception as e:
            print(f'  multpl.com page {page}: {e}')
            break
        
        rows = re.findall(r'<tr[^>]*>\s*<td>(.*?)</td>\s*<td>\s*(?:&#x2002;\s*)?([\d.]+)', html)
        if not rows: break
        
        for date_str, val_str in rows:
            if 'Date' in date_str: continue
            try:
                val = float(val_str.strip())
                dt = datetime.datetime.strptime(date_str.strip(), '%b %d, %Y')
                ts = int((dt - datetime.datetime(1970, 1, 1)).total_seconds())
                all_rows.append({'t': ts, 'v': round(val, 2)})
            except: pass
    
    # Sort, deduplicate
    all_rows.sort(key=lambda r: r['t'])
    seen, unique = set(), []
    for r in all_rows:
        if r['t'] not in seen:
            seen.add(r['t'])
            unique.append(r)
    
    print(f'  Shiller PE (multpl.com): {len(unique)} monthly points, latest={unique[-1]["v"]}')
    return unique

def main():
    print('Fetching all range data...')
    all_data = {}
    for label, rng in RANGES.items():
        for sym in ['^TNX', '^IRX']:
            key = f'{sym}_{label}'
            all_data[key] = fetch(sym, rng)
            print(f'  {sym} {label}: {len(all_data[key])} pts')

    # Live prices — use retry wrapper to handle transient 403s
    live = {}
    for sym in ['^TNX', '^IRX']:
        url = f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=1d'
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json'
        })
        last_err = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    j = json.loads(resp.read())
                live[sym] = j['chart']['result'][0]['meta']['regularMarketPrice']
                break
            except Exception as e:
                last_err = e
                print(f'  Live price {sym} retry {attempt+1}: {e}')
                time.sleep(2)
        else:
            raise Exception(f'Failed to fetch live price for {sym}: {last_err}')

    spread = round(live['^TNX'] - live['^IRX'], 4)
    print(f'Live: TNX={live["^TNX"]}, IRX={live["^IRX"]}, Spread={spread}')

    # Build pre-computed spreads
    ranges_data = {}
    for label in RANGES:
        tnx_key = f'^TNX_{label}'
        irx_key = f'^IRX_{label}'
        irx_map = {t: v for t, v in all_data[irx_key]}
        points = []
        for t, tnx_v in all_data[tnx_key]:
            if t in irx_map:
                s = round(tnx_v - irx_map[t], 4)
                points.append({'t': t, 'tnx': tnx_v, 'irx': irx_map[t], 's': s})
        ranges_data[label] = points

    # Inline data into HTML
    ranges_js = json.dumps(ranges_data, separators=(',', ':'))
    live_js = json.dumps(live)

    # Read current HTML first (needed for Shiller fallback)
    html_path = os.path.join(BASE, 't10y3m-dashboard.html')
    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()

    # Also fetch Shiller PE data.
    # multpl.com is unreachable in some network environments (502); Shiller PE is
    # monthly data, so on failure we keep the previously embedded series instead
    # of aborting the whole daily update.
    print('Fetching Shiller PE data...')
    shiller_rows = []
    try:
        shiller_rows = fetch_shiller_pe()
    except Exception as e:
        print(f'  Shiller PE fetch error: {e}')
    if not shiller_rows:
        m = re.search(r'const SHILLER_DATA = (\[.*?\]);', html, flags=re.DOTALL)
        if m:
            shiller_rows = json.loads(m.group(1))
            print(f'  Fallback: reuse embedded SHILLER_DATA ({len(shiller_rows)} points, latest={shiller_rows[-1]["v"]})')
        else:
            raise Exception('Shiller PE data unavailable and no embedded fallback found')
    shiller_js = json.dumps(shiller_rows, separators=(',', ':'))

    # Replace RANGES_DATA
    pattern = r'(const RANGES_DATA = )\{.*?\};(?=\s*\n\s*const SHILLER_DATA)'
    replacement = f'\\1{ranges_js};'
    html = re.sub(pattern, replacement, html, count=1, flags=re.DOTALL)

    # Replace SHILLER_DATA
    pattern_s = r'(const SHILLER_DATA = )\[.*?\];(?=\s*\n\s*const LIVE_PRICES)'
    replacement_s = f'\\1{shiller_js};'
    html = re.sub(pattern_s, replacement_s, html, count=1, flags=re.DOTALL)

    # Replace LIVE_PRICES
    pattern2 = r'(const LIVE_PRICES = )\{.*?\};'
    replacement2 = f'\\1{live_js};'
    html = re.sub(pattern2, replacement2, html, count=1)

    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)

    print('HTML updated with fresh data.')
    print(f'Output: {html_path} ({os.path.getsize(html_path)} bytes)')

if __name__ == '__main__':
    main()
