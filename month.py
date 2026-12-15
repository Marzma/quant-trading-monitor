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
    import numpy as np
    rules['5/20']=x.rolling(5).mean()>m
    rules['Breakout10']=revert(x>x.shift().rolling(10).max(),x<x.shift().rolling(5).min())
    starts=np.arange(100,len(x)-21)
    indices=starts[:,None]+np.arange(21)
    for rule,target in rules.items():
        pos=target.astype(int).values[indices-1]
        trades=np.abs(np.diff(pos,axis=1,prepend=0,append=0)).sum(axis=1)
        r=np.prod(1+pos*gbp[n].pct_change().values[indices+1],axis=1)*.9985**trades-1
        if rule=='Hold':
            base=r
            assert np.allclose(base,gbp[n].values[starts+21]/gbp[n].values[starts]*.9985**2-1)
        for period,mask in [('All',starts>=100),('Trailing year',x.index[starts]>='2025-12-15'),('Non-overlapping',(starts[-1]-starts)%21==0),('New entry',target.astype(int).diff().values[starts-1]==1)]:
            a=r[mask]; b=base[mask]
            if len(a): rows.append([n,rule,period,len(a),*((np.array([(a>b+1e-10).mean(),(a>0).mean(),a.mean(),(a-b).mean(),a.min(),(trades[mask]==0).mean()])*100).round(2))])
df=pd.DataFrame(rows,columns='Symbol Strategy Period Windows BeatRate% ProfitRate% MeanReturn% MeanExcessPP Worst% IdleRate%'.split())
df.to_csv('monthly.csv',index=False,encoding='utf-8-sig')
print(x.index[100],x.index[-1])
print(df[(df.Period.isin(['All','Trailing year'])) | (df.Strategy.isin(['MACD','RSI']))].to_string(index=False))
