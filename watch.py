"""Standalone public daily-price monitor. No broker connection."""
import json, sys, os, tempfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import requests
import pandas as pd

os.chdir(Path(__file__).resolve().parent)
from settings import rules
groups={'示例':{k:k for k in rules}}
symbols={k:v for group in groups.values() for k,v in group.items()}
now=datetime.now(ZoneInfo('Europe/London'))
online='--refresh' in sys.argv
def save(path,data):
    with tempfile.NamedTemporaryFile(dir='.',delete=False) as f:
        f.write(data if isinstance(data,bytes) else data.encode())
    os.replace(f.name,path)

def parse(raw,name):
    d=json.loads(raw)['chart']['result'][0]
    meta=d['meta']
    local=now.astimezone(ZoneInfo(meta['exchangeTimezoneName']))
    idx=pd.to_datetime(d['timestamp'],unit='s',utc=True).tz_convert(local.tzinfo).tz_localize(None).normalize()
    s=pd.Series(d['indicators']['adjclose'][0]['adjclose'],index=idx,dtype=float)
    # Allow at least 30 minutes after regular close.
    cutoff=local.date() if local.hour >= (18 if name.endswith('.L') else 17) else local.date()-timedelta(days=1)
    s=s[s.index<=pd.Timestamp(cutoff)]
    s=s[~s.index.duplicated(keep='last')]
    s=s.loc[:s.last_valid_index()]
    currency=meta['currency']
    if (meta['symbol']!=name or len(s)<110 or not s.index.is_monotonic_increasing
        or not s.tail(110).between(0.00001,1e8).all()
        or currency not in (('GBp','GBP') if name.endswith('.L') else ('USD',))):
        raise ValueError('Invalid series')
    return s/(100 if currency=='GBp' else 1)

def calc(s):
    a,b=s.rolling(20).mean(),s.rolling(50).mean()
    cross=(a>=b).astype(int).diff().where(b.shift().notna())
    return a,b,cross[cross.abs()==1].map({1:'金叉',-1:'死叉'})

def chart(s,a,b):
    df=pd.concat([s,a,b],axis=1).tail(60)
    low=df.min().min()
    span=df.max().max()-low or 1
    svg='<svg viewBox="0 0 300 90" role="img" aria-label="近60个交易日复权价与均线">'
    for c,color in enumerate(['#9cabb6','#1464dc','#db7900']):
        pts=' '.join(f'{i*5+2},{85-80*(v-low)/span:.1f}' for i,v in enumerate(df.iloc[:,c]))
        svg+=f'<polyline fill="none" stroke="{color}" stroke-width="1.8" points="{pts}"/>'
    return svg+'</svg>'

def main():
    Path('daily').mkdir(exist_ok=True)
    state=Path('daily/seen.json')
    seen=json.loads(state.read_text()) if state.exists() else {}
    cards={}
    events=[]
    issues=[]
    for name,title in symbols.items():
        file=Path('daily',name+'.json')
        cached=file if file.exists() else Path('prices',name+'.json')
        note=''
        try:
            if online:
                try:
                    r=requests.get('https://query1.finance.yahoo.com/v8/finance/chart/'+name+'?range=5y&interval=1d',headers={'User-Agent':'Mozilla/5.0'},timeout=15)
                    r.raise_for_status()
                    s=parse(r.content,name)
                    if name in seen and str(s.index[-1].date())<seen[name]:
                        raise ValueError('Older data')
                    save(file,r.content)
                except Exception as exc:
                    note='更新失败 · 缓存'
                    issues.append(name+' '+type(exc).__name__)
            if not online or note:
                s=parse(cached.read_bytes(),name)
            a,b,cross=calc(s)
            day=str(s.index[-1].date())
            if (now.date()-s.index[-1].date()).days>3:
                note='行情滞后 '+note
                issues.append(name+' 数据截至 '+day)
            if name not in seen: seen[name]=day
            if not note and (online or name not in seen):
                prev=seen.get(name,day)
                if pd.Timestamp(prev)<s.index[50]:
                    issues.append(name+' 历史不足以补查')
                for dt,signal in cross.items():
                    if str(dt.date())>prev:
                        events.append(f'{name} {dt.date()} {signal} MA20 {a[dt]:.4f} MA50 {b[dt]:.4f}')
                seen[name]=day
            gap=a.iloc[-1]/b.iloc[-1]-1
            last=f'{cross.index[-1].date()} · {cross.iloc[-1]}' if len(cross) else '暂无'
            status=cross.get(s.index[-1],'短线上方' if gap>=0 else '短线下方')
            unit='£' if name.endswith('.L') else '$'
            print(name,day,status,last)
            cards[name]=f"""<article><header><strong>{name}</strong>{title}</header>
            <small>{day}　{note}</small><h2>{unit}{s.iloc[-1]:,.2f} <span style="color:{'#08775f' if gap>=0 else '#b14e34'}">{status}</span></h2>
            {chart(s,a,b)}<header><b>20　{a.iloc[-1]:.3f}</b><em>50　{b.iloc[-1]:.3f}</em></header>
            <p>均线差幅　{gap:+.2%}</p>最近交叉　{last}</article>"""
        except Exception as exc:
            issues.append(name+' 无可用数据 '+type(exc).__name__)
            cards[name]=f'<article>{name} 暂无可靠数据</article>'
    html="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>双均线观察</title>
    <style>body{background:#eef3f5;color:#193548;font:15px system-ui;margin:4% auto;width:92%;max-width:1120px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:18px}article{background:white;padding:22px;border-radius:16px;box-shadow:0 3px 12px #13374909}header,h2{display:flex;justify-content:space-between;align-items:center}strong{font-size:20px}span{font-size:15px}small,footer{color:#526573}b{color:#1464dc}em{color:#a25a00;font-style:normal}footer{margin:24px 0;line-height:1.9}aside{color:#aa4320}</style>"""
    html+=f'<h1>双均线观察</h1><p>伦敦时间 {now:%Y-%m-%d %H:%M} · {"联网检查" if online else "离线快照"} · 仅观察</p><aside>{" ｜ ".join(issues)}</aside>'
    html+='<p>近 60 个交易日　灰色 复权收盘价　<b>蓝色 MA20</b>　<em>橙色 MA50</em></p>'
    for title,group in groups.items():
        html+=f'<h2>{title} · {len(group)}</h2><main>'+''.join(cards[n] for n in group)+'</main>'
    html+='<footer>Yahoo Finance 日线 · 各市场独立计算，伦敦证券以英镑显示，美股以美元显示。均线差幅 = MA20 ÷ MA50 − 1。<br>短线上方表示 MA20 ≥ MA50，下方表示 MA20 &lt; MA50。只有从下方转到上方才记金叉，反向为死叉。最近交叉可能发生在过去。<br>行情可能延迟或修订。此页为静态快照，更新后请重新载入。系统不读取账户、不下单。</footer></html>'
    save('双均线.html',html)
    if events:
        with open('daily/events.log','a') as f: print(*events,sep='\n',file=f)
    save(state,json.dumps(seen))
    print('新增交叉',events,'异常',issues)
    if issues: sys.exit(1)
if __name__=='__main__': main()
