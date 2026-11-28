"""For each shortlisted site: which zip members cover the chosen window, and how many compressed bytes we must fetch."""
import json, datetime as dt, sys
from remote_zip import index, data_offset
recs = {r['id']: r for r in json.load(open('es_records.json'))}
sites = {s['id']: s for s in json.load(open('es_sites.json'))}
res = {r['id']: r for r in json.load(open('passes_0406.json'))}
ids = [int(x) for x in sys.argv[1].split(',')]
plan = {}
for rid in ids:
    r = res[rid]; w = r['window']; s0 = dt.datetime.fromisoformat(w['start_utc']).replace(tzinfo=None); s1 = s0 + dt.timedelta(minutes=40)
    files = [f for f in sites[rid]['files'] if dt.datetime.fromisoformat(f['t']) < s1 and dt.datetime.fromisoformat(f['t']) + dt.timedelta(seconds=f['dur']) > s0]
    sizes = dict(recs[rid]['files'])
    rz = [k for k in sizes if k.lower().endswith('.zip')]
    for f in files:
        if not f['zip'] and f['name'] not in sizes and len(rz) == 1: f['zip'] = rz[0]
    zips = {f['zip'] for f in files if f['zip']}
    need = 0; members = []
    for f in files:
        if f['zip']: continue
        if f['name'] not in sizes: raise SystemExit(f"{f['name']} not in record {rid}")
        t0 = dt.datetime.fromisoformat(f['t'])
        skip_s = max(0, (s0 - t0).total_seconds())
        nbytes = int(min(f['dur'] - skip_s, 2405) * 96000)
        need += nbytes
        members.append(dict(zip=None, name=f['name'], file_size=sizes[f['name']], t=f['t'], dur=f['dur'], method=0, fetch_bytes=nbytes, csize=1, usize=1))
    for zn in zips:
        z, fh = index(rid, zn, sizes[zn])
        names = {i.filename.split('/')[-1]: i for i in z.infolist()}
        print('   ', zn, len(names), 'members', flush=True)
        for f in files:
            if f['zip'] != zn: continue
            info = names[f['name']]
            t0 = dt.datetime.fromisoformat(f['t'])
            skip_s = max(0, (s0 - t0).total_seconds())
            frac = min(1, (skip_s + 2400 + 5) / f['dur'])
            nbytes = int(info.compress_size * frac)
            need += nbytes
            members.append(dict(zip=zn, zip_size=sizes[zn], name=info.filename, t=f['t'], dur=f['dur'], method=info.compress_type,
                                header_offset=info.header_offset, csize=info.compress_size, usize=info.file_size, fetch_bytes=nbytes))
    plan[rid] = dict(esid=r['esid'], state=r['state'], members=members, fetch_mb=round(need / 1e6))
    print(f"ESID {r['esid']:>4} {r['state']:<15} {r['sched']:>4}  {len(members):2d} members  fetch ~{need/1e6:7.0f} MB  direct {members[0]['zip'] is None}", flush=True)
json.dump(plan, open('dl_plan.json', 'w'), indent=1)
