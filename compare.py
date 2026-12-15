from watch import parse,Path,pd,json,groups,save
names=list(groups["Watchlist"])
prices=pd.DataFrame({n:parse(Path('daily',n+'.json').read_bytes(),n) for n in names})
prices=prices.dropna()
if len(prices)<252: raise ValueError("Need 252 shared sessions")
d=json.loads(Path('daily/GBPUSD=X.json').read_text())['chart']['result'][0]
fx=pd.Series(d['indicators']['adjclose'][0]['adjclose'],index=pd.to_datetime(d['timestamp'],unit='s').normalize())
fx=fx[~fx.index.duplicated(keep='last')].dropna().reindex(prices.index,method='ffill',tolerance=pd.Timedelta('4D'))
assert fx.notna().all()
gbp=prices.copy()
for symbol in names:
    if not symbol.endswith('.L'): gbp[symbol]=prices[symbol]/fx
rows=[]
for n,x in prices.items():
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
    for rule,target in rules.items():
        for period,start in [('Full sample',100),('Trailing year',prices.index.searchsorted(prices.index[-1]-pd.DateOffset(years=1)))]:
            pos=target.astype(int).shift(1).iloc[start:]
            change=pos.diff().fillna(pos)
            ret=gbp[n].pct_change().loc[pos.index]*pos.shift().fillna(0)
            cost=change.abs()*0.0015
            equity=((1+ret)*(1-cost)).cumprod()
            dd=(equity/equity.cummax().clip(lower=1)-1).min()
            rows.append([period,n,rule,equity.index[0].date(),equity.index[-1].date(),equity.iloc[-1]-1,dd,int(change.abs().sum())])
df=pd.DataFrame(rows,columns=['Period','Symbol','Strategy','Start','End','TotalReturn','MaxDrawdown','Trades'])
assert len(df)==10*len(names) and df.notna().all().all()
df.to_csv('comparison.csv',index=False,encoding='utf-8-sig')
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Strategy comparison</title><style>body{max-width:1050px;margin:4% auto;padding:12px;font:16px/1.7 system-ui;color:#20394b}table{width:100%;border-collapse:collapse}th,td{padding:7px;text-align:right;border-bottom:1px solid #dce5ec;white-space:nowrap}th{background:#e7f3f4}section{overflow:auto}b{color:#087362}</style><h1>Strategy comparison</h1><p>Green highlights the highest cumulative GBP return per symbol. Signals use adjusted daily closes after a 100-session warm-up. USD prices are converted using GBPUSD, carrying rates forward for up to four days.</p><p>Each period begins in cash. Long-only trades execute at the next close and cost 0.15% per side. Cash earns no interest. Positions are marked to market at the end. Taxes and slippage are excluded. The trailing year overlaps the full sample.</p>"""
for label,g in df.groupby('Period',sort=False):
    table=g.pivot(index='Symbol',columns='Strategy',values='TotalReturn').loc[names,['Hold','MA20_50','MACD','RSI','Bollinger']]
    win=g.loc[g.groupby('Symbol').TotalReturn.idxmax()].set_index('Symbol').loc[names]
    print(label,win.iloc[0].Start,win.iloc[0].End)
    print(pd.concat([win[['Strategy','TotalReturn','MaxDrawdown']],table.Hold,table.iloc[:,1:].idxmax(axis=1)],axis=1).round(4))
    fmt=lambda r:[f'<b>{v:.2%}</b>' if v==r.max() else f'{v:.2%}' for v in r]
    show=pd.DataFrame([fmt(r) for _,r in table.iterrows()],index=names,columns=table.columns)
    show['Top strategy drawdown']=win.MaxDrawdown.map('{:.2%}'.format)
    html+=f'<h2>{label} {win.iloc[0].Start} to {win.iloc[0].End}</h2><section>'+show.to_html(escape=False,border=0)+'</section>'
html+='<details><summary>View drawdowns and trade counts</summary><section>'+df.to_html(index=False,border=0,formatters={k:'{:.2%}'.format for k in ['TotalReturn','MaxDrawdown']})+'</section></details>'
save('comparison.html',html)
