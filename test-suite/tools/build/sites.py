import csv, json, datetime as dt, collections, sys
HDR = 488
recs = {r['id']: r for r in json.load(open('es_records.json'))}
out = []
for rid, r in recs.items():
    try:
        rows = list(csv.DictReader(open(f'es_lists/{rid}.csv', errors='replace')))
    except FileNotFoundError:
        continue
    files = []
    for x in rows:
        n = x.get('File Name', '')
        if not n.upper().endswith('.WAV'): continue
        s = x.get('File size (Bytes)', '')
        if not s.isdigit() or int(s) <= HDR: continue
        try: t = dt.datetime.strptime(n[:15], '%Y%m%d_%H%M%S')
        except ValueError: continue
        note = x.get('Notes', '')
        zipn = note.replace('Archived in ', '').strip() if 'Archived in' in note else None
        files.append(dict(name=n, t=t, dur=(int(s) - HDR) / 96000, size=int(s), zip=zipn))
    if not files: continue
    files.sort(key=lambda f: f['t'])
    durs = collections.Counter(round(f['dur']) for f in files)
    typ = durs.most_common(1)[0][0]
    gaps = [(b['t'] - a['t']).total_seconds() - a['dur'] for a, b in zip(files, files[1:])]
    med_gap = sorted(gaps)[len(gaps) // 2] if gaps else 0
    sched = 'gapped' if med_gap > 2.5 else ('60s' if 50 <= typ <= 70 else ('long' if typ >= 600 else 'other'))
    # continuous intervals (allow <=2.5 s joins)
    iv = []
    for f in files:
        a = f['t']; b = a + dt.timedelta(seconds=f['dur'])
        if iv and (a - iv[-1][1]).total_seconds() <= 2.5: iv[-1][1] = max(iv[-1][1], b); iv[-1][2].append(f)
        else: iv.append([a, b, [f]])
    out.append(dict(id=rid, esid=r['esid'], lat=r['lat'], lon=r['lon'], title=r['title'], doi=r['doi'], sched=sched,
                    intervals=[(a.isoformat(), b.isoformat(), len(fs)) for a, b, fs in iv],
                    files=[dict(name=f['name'], t=f['t'].isoformat(), dur=f['dur'], size=f['size'], zip=f['zip']) for f in files]))
json.dump(out, open('es_sites.json', 'w'))
conus = [s for s in out if s['lat'] and 24 < s['lat'] < 50 and -125 < s['lon'] < -66]
print(len(out), 'sites with audio;', len(conus), 'in the continental US')
print('schedule:', collections.Counter(s['sched'] for s in conus))
for day in ['2024-04-06', '2024-04-07', '2024-04-09', '2024-04-10']:
    d0 = dt.datetime.fromisoformat(day + 'T13:00'); d1 = dt.datetime.fromisoformat(day + 'T23:59')
    n = 0
    for s in conus:
        if s['sched'] not in ('60s', 'long'): continue
        cov = sum(max(0, (min(dt.datetime.fromisoformat(b), d1) - max(dt.datetime.fromisoformat(a), d0)).total_seconds()) for a, b, _ in s['intervals'])
        if cov >= 4 * 3600: n += 1
    print(day, 'continuous sites with >= 4 h of daytime audio (13-24 UTC):', n)
