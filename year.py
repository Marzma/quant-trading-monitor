from watch import parse,Path,pd,json,symbols,save
import numpy as np
d=json.loads(Path('daily/GBPUSD=X.json').read_text())['chart']['result'][0]
fx=pd.Series(d['indicators']['adjclose'][0]['adjclose'],index=pd.to_datetime(d['timestamp'],unit='s').normalize())
fx=fx[~fx.index.duplicated(keep='last')].dropna()
rows=[]
events=[]
for n in symbols:
    x=parse(Path('daily',n+'.json').read_bytes(),n).dropna()
    p=x if n.endswith('.L') else x/fx.reindex(x.index,method='ffill',tolerance=pd.Timedelta('4D'))
    assert p.notna().all()
    m=x.rolling(20).mean()
    sd=x.rolling(20).std()
    delta=x.diff()
    smooth=lambda a:a.ewm(alpha=1/14,adjust=False).mean()
    rsi=100*smooth(delta.clip(lower=0))/smooth(delta.abs())
    ema=lambda a,k:a.ewm(span=k,adjust=False).mean()
    macd=ema(x,12)-ema(x,26)
    def revert(entry,exit):
        return pd.Series(float('nan'),index=x.index).mask(entry,1).mask(exit,0).ffill().fillna(0)
    rules={'Hold':x>0,'MA20_50':m>=x.rolling(50).mean(),'MACD':macd>ema(macd,9),'RSI':revert(rsi<30,rsi>=50),'Bollinger':revert(x<m-2*sd,x>=m)}
    import numpy as np
    rules['5/20']=x.rolling(5).mean()>m
    rules['Breakout10']=revert(x>x.shift().rolling(10).max(),x<x.shift().rolling(5).min())
    rules['50/200']=x.rolling(50).mean()>x.rolling(200).mean()
    idx=x.index
    starts=idx.searchsorted(pd.date_range(max(idx[200],pd.Timestamp('2022-11-01')),idx[-1],freq='MS'))
    def end(i): return idx.searchsorted(idx[i]+pd.DateOffset(years=1))
    for rule,target in rules.items():
        pos=target.astype(int).shift(1,fill_value=0).to_numpy()
        buys=np.flatnonzero(np.diff(pos,prepend=0)>0)
        for i in buys:
            if i>=200 and end(i)<len(idx):
                events.append([n,rule,idx[i].date(),idx[end(i)].date(),p.iloc[end(i)]/p.iloc[i]*.9985**2-1])
        for i in starts:
            j=end(i)
            if j>=len(idx): continue
            for kind in (['Hold'] if rule=='Hold' else ['Follow','Wait']):
                z=pos[i:j].copy()
                if kind=='Wait':
                    z[:]=0
                    future=buys[(buys>=i)&(buys<j)]
                    if len(future): z[future[0]-i:]=1
                trades=np.abs(np.diff(z,prepend=0,append=0))
                returns=p.values[i+1:j+1]/p.values[i:j]-1
                curve=np.r_[1,(1+returns*z)].cumprod()*.9985**trades.cumsum()
                dd=(curve/np.maximum.accumulate(np.r_[1,curve])[1:]-1).min()
                base=p.iloc[j]/p.iloc[i]*.9985**2-1
                if kind=='Hold': assert abs(curve[-1]-1-base)<1e-8
                rows.append([n,kind,rule,idx[i].date(),idx[j].date(),curve[-1]-1,dd,base,trades.sum()])
df=pd.DataFrame(rows,columns='Symbol Mode Rule Start End Return Drawdown Benchmark Trades'.split())
df['Excess']=df.Return-df.Benchmark
df['Outperformed']=df.Excess>1e-8
df['Positive']=df.Return>0
df['Traded']=df.Trades>0
df.to_csv('annual_windows.csv',encoding='utf-8-sig',index=False)
ev=pd.DataFrame(events,columns='Symbol Rule Entry Exit YearReturn'.split())
ev.to_csv('annual_entries.csv',encoding='utf-8-sig',index=False)
g=df.groupby(['Symbol','Mode','Rule'],sort=False).agg(Windows=('Return','size'),Median=('Return','median'),Mean=('Return','mean'),Minimum=('Return','min'),WorstDrawdown=('Drawdown','min'),BeatRate=('Outperformed','mean'),ProfitRate=('Positive','mean'),MedianExcess=('Excess','median'),Participation=('Traded','mean'),Trades=('Trades','mean')).reset_index()
g.to_csv('annual_summary.csv',index=False,encoding='utf-8-sig')
for n in symbols:
    a=g[g.Symbol==n]
    print(n,a.Windows.iloc[0],*[f'{r.Mode} {r.Rule} {r.Median:.0%}/{r.Minimum:.0%}/{r.WorstDrawdown:.0%}/{r.BeatRate:.0%}' for r in [a.iloc[0]]+[a[a.Mode==k].nlargest(1,'Median').iloc[0] for k in ['Follow','Wait']]])
print(g[(g.BeatRate>=.6)&(g.Windows>20)].round(2).to_string(index=False))
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>One-year strategy review</title><style>body{max-width:1100px;margin:4% auto;padding:12px;font:16px/1.65 system-ui;color:#173849}details{border-top:1px solid #c5d6db;padding:12px;overflow:auto}summary{cursor:pointer;font-weight:700}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{padding:6px;text-align:right;border-bottom:1px solid #ddd}th{background:#e3f3f2}p{max-width:900px}</style><h1>One-year strategy review · Rolling windows</h1>
<p>Each window starts on the first available session of a month and ends on the first session on or after its anniversary. Windows overlap. Compare each strategy with holding the same instrument over the same dates.</p>
<p>Hold buys immediately. Wait enters on the next new signal and holds until the window ends. If no signal occurs, the return is zero. Follow trades each change in the target position.</p>
<p>Signals use local adjusted closes after 200 sessions of warm-up. Trades execute at the next available close with a 0.15% cost per side, including the final sale. Returns are in GBP. Cash earns no interest. Taxes and slippage are excluded. BeatRate measures the share of windows that beat Hold. Trades counts each side separately.</p>"""
for n in symbols:
    a=g[g.Symbol==n].copy()
    a.loc[a.Mode=='Hold','BeatRate']=float('nan')
    b=ev[ev.Symbol==n].groupby('Rule').YearReturn.agg(['count','median','min']).rename(columns={'count':'EntryDates','median':'MedianReturn','min':'MinReturn'})
    html+=f'<details><summary>{n} {symbols[n]} | Median buy-and-hold return {a.iloc[0].Median:.1%}</summary>'
    html+=a.drop(columns='Symbol').to_html(index=False,border=0,na_rep='—',formatters={**{c:'{:.1%}'.format for c in a.columns[4:-1]},'Trades':'{:.1f}'.format})
    html+='<h3>One year from each new entry</h3>Only completed years count. Holding periods can overlap.'+b.to_html(border=0,float_format='{:.1%}'.format)+'</details>'
save('annual.html',html)
