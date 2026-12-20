"""Reproducible, offline fixture only. Never run this in the website or production Actions.
Input directory contains a pinned state/sida.json, state/history.csv, state/portfolio.json.
usage: python3 tests/export_fixture.py /path/to/checkout /tmp/fixture
"""
import csv, json, sys, hashlib
from decimal import Decimal as D
from pathlib import Path
from datetime import date, timedelta
SOURCE = "042ea6424c2443f77857e841316b65811a61ae4e"
DIGEST = "d71ad667f3e95ba917e374591ce631ac3932512effdf11df3c1a02c8c36879a7"
def hashed(b): return hashlib.sha256(b).hexdigest()
def export(root, out):
    src = root / 'state'
    raw = (src / 'sida.json').read_bytes()
    assert hashed(raw) == DIGEST, 'Only the audited fixture is supported'
    s = json.loads(raw)
    pf = json.loads((src / 'portfolio.json').read_bytes())
    csvs = list(csv.DictReader((src / 'history.csv').open()))
    meta, kpi = s['meta'], s['kpi']
    stamp = {'snapshot_id': SOURCE, 'data_date':meta['data_date'], 'schema_version':'1.0.0'}
    assert len(pf['positions']) == kpi['positions'] == len(s['holdings']) == 13
    assert len(pf['trades']) == kpi['trades'] == len(s['trades']) == 21
    assert len(s['history']) == len(csvs) == 15
    assert D(csvs[-1]['nav_sek']) == D(str(kpi['nav'])) == D('60386.84')
    assert D(csvs[-1]['cash_sek']) == D(str(kpi['cash'])) == D('12381.19')
    assert len({r['data_date'] for r in csvs}) == 14
    assert meta['data_date'] == csvs[-1]['data_date'] == '2026-12-18'
    assert all(t['date']==p['date'] and t['ticker']==p['ticker'] and t['side']==p['side'] and t['price']==p['price'] for t,p in zip(pf['trades'],s['trades']))
    # Fixture reference calculations are isolated here, tested against independent CSV and published returns.
    def indexed(value, base):
        return float((D(str(value)) / D(str(base)) - 1).quantize(D('0.00000001')))
    first = s['history'][0]
    points=[]
    for i,(r,h) in enumerate(zip(csvs,s['history'])):
        assert r['data_date'] == h['d']
        assert abs(float(r['nav_sek'])/float(r['units'])-h['nav']) < 1e-8
        values={'nav': indexed(h['nav'], first['nav'])}
        for t,price in h['b'].items():
            assert float(r[t]) == price
            values[t] = indexed(price,first['b'][t])
        points.append({'d':h['d'],'run':r['date'],'v':values})
    assert all(v==0 for v in points[0]['v'].values())
    assert round(points[-1]['v']['nav'],4) == kpi['ret'] == 0.0064
    for b,ret in zip(s['bench'],s['bench_since']):
        assert round(points[-1]['v'][b['t']],4)==ret
    excess_pp = round((points[-1]['v']['nav'] - points[-1]['v']['ACWI'])*100,2)
    assert excess_pp == 0.93 and s['bench_since']==[-0.0028,-0.009,0.009]
    groups = [
        ('world','Globala ETF:er',['VT','ACWI']),
        ('equity','Aktier',[h['t'] for h in s['holdings'] if h['region']!='ETF']),
        ('cash','Kassa',[]), ('sweden','Svensk ETF',['XACT-OMXS30.ST'])]
    allocation=[]
    for key,label,tickers in groups:
        rows=[h for h in s['holdings'] if h['t'] in tickers]
        w=round(sum(h['w'] for h in rows),4) if tickers else round(kpi['cash']/kpi['nav'],4)
        value=sum(h['v'] for h in rows) if tickers else kpi['cash']
        allocation.append(dict(id=key,label=label,tickers=tickers,w=w,v=value))
    assert [a['w'] for a in allocation]==[0.3868,0.3598,0.205,0.0483]
    assert abs(sum(a['w'] for a in allocation)-1) <= 0.0002
    assert abs(sum(a['v'] for a in allocation)-kpi['nav']) < 1
    assert sorted(t for a in allocation for t in a['tickers']) == sorted(pf['positions'])
    files={}
    def write(path,obj):
        p = out / path
        p.parent.mkdir(parents=True,exist_ok=True)
        data = json.dumps({**stamp,**obj},ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
        files[path] = hashed(data)
        p.write_bytes(data)
    holdings=[]
    for h in s['holdings']:
        t=h['t']
        assert t in pf['positions']
        pos=s['positions'][t]
        assert pos['last']==s['charts'][t]['dv'][-1]
        holdings.append({**{k:v for k,v in h.items() if k not in ('thesis','note')},
                         'name':s['names'][t], 'position':pos, 'thesis_status':h['thesis']['status']})
    metrics={k:{'value':None,'n':None,'tillräckligt':None} for k in ('volatility','sharpe','drawdown')}
    metrics.update(excess_acwi_pp=excess_pp,after_ai_cost_ret=None)
    meeting=s['meetings'][-1]
    overview={k:s[k] for k in ('meta','kpi','bench','bench_since','history','pending','market','sentiment','rules','deposits','deposit_plan')}
    overview.update(holdings=holdings, allocation=allocation, metrics=metrics, instruments=s['names'],
        performance=dict(points=points,n=len(points),date_count=len(set(p['d'] for p in points)),unit='fraction_since_start'),
        status=dict(next_meeting=None,last_meeting=meeting['date'],mode=s['vakt']['typ'],tier=s['tier']['name'],run_status=None),
        latest=dict(date=meeting['date'],number=meta['meeting'],summary=meeting['chair']['summary'],next=meeting['chair']['next']))
    write('overview.json',overview)
    write('trades.json',dict(trades=s['trades'],partial=False))
    for t,chart in s['charts'].items():
        h=next((x for x in s['holdings'] if x['t']==t),{})
        assert len(chart['do'])==len(chart['dv']) and len(chart['io'])==len(chart['iv'])
        assert date.fromisoformat(chart['d0'])+timedelta(days=chart['do'][-1])<=date.fromisoformat(meta['data_date'])
        assert all(sorted(set(chart[k]))==chart[k] for k in ('do','io'))
        write('instruments/'+t+'.json',dict(ticker=t,name=s['names'][t],position=s['positions'].get(t),charts=chart,
              fund=s['fund'].get(t),analys=s['analys'].get(t),thesis=h.get('thesis'),note=h.get('note'),
              signal=h.get('signal'),candidate=next((x for x in s['candidates'] if x['t']==t),None)))
    assert len(files)==28
    write('manifest.json',dict(fixture=True,genererad=None,source_sha256=DIGEST,files=files.copy()))
    print('OK · pinned source, CSV + holdings + trades + 4 series + allocation + 26 instruments')
if __name__=='__main__': export(Path(sys.argv[1]),Path(sys.argv[2]))
