from watch import parse,Path,pd,json,groups,save
names=list(groups["示例"])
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
    rules={'持有':x>0,'双均线':m>=x.rolling(50).mean(),'MACD':macd>ema(macd,9),'RSI':revert(rsi<30,rsi>=50),'布林带':revert(x<m-2*sd,x>=m)}
    for rule,target in rules.items():
        for period,start in [('全期',100),('近一年',prices.index.searchsorted(prices.index[-1]-pd.DateOffset(years=1)))]:
            pos=target.astype(int).shift(1).iloc[start:]
            change=pos.diff().fillna(pos)
            ret=gbp[n].pct_change().loc[pos.index]*pos.shift().fillna(0)
            cost=change.abs()*0.0015
            equity=((1+ret)*(1-cost)).cumprod()
            dd=(equity/equity.cummax().clip(lower=1)-1).min()
            rows.append([period,n,rule,equity.index[0].date(),equity.index[-1].date(),equity.iloc[-1]-1,dd,int(change.abs().sum())])
df=pd.DataFrame(rows,columns=['期间','代码','策略','起始','结束','累计收益','最大回撤','单边次数'])
assert len(df)==10*len(names) and df.notna().all().all()
df.to_csv('策略比较.csv',index=False,encoding='utf-8-sig')
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>多标的策略比较</title><style>body{max-width:1050px;margin:4% auto;padding:12px;font:16px/1.7 system-ui;color:#20394b}table{width:100%;border-collapse:collapse}th,td{padding:7px;text-align:right;border-bottom:1px solid #dce5ec;white-space:nowrap}th{background:#e7f3f4}section{overflow:auto}b{color:#087362}</style><h1>多标的</h1><p>按每只股票的英镑累计收益比较，绿色粗体为该行最高值。Yahoo Finance 美元复权日线，按 GBPUSD 折算，缺汇率时最多沿用四天。前 100 个交易日预热。两段分别从现金开始，前一交易日收盘信号决定下一收盘仓位，单边成本 0.15%，现金无息，期末按市值计算，不另计滑点或税费。</p><p>双均线 20/50，MACD 12/26/9，RSI 14 低于 30 入、达到 50 出，布林带 20 日跌破下轨入、回到均线出（两倍标准差）。只做多。近一年包含在全期内，历史排名无法预测未来。</p>"""
for label,g in df.groupby('期间',sort=False):
    table=g.pivot(index='代码',columns='策略',values='累计收益').loc[names,['持有','双均线','MACD','RSI','布林带']]
    win=g.loc[g.groupby('代码').累计收益.idxmax()].set_index('代码').loc[names]
    print(label,win.iloc[0].起始,win.iloc[0].结束)
    print(pd.concat([win[['策略','累计收益','最大回撤']],table.持有,table.iloc[:,1:].idxmax(axis=1)],axis=1).round(4))
    fmt=lambda r:[f'<b>{v:.2%}</b>' if v==r.max() else f'{v:.2%}' for v in r]
    show=pd.DataFrame([fmt(r) for _,r in table.iterrows()],index=names,columns=table.columns)
    show['领先策略最大回撤']=win.最大回撤.map('{:.2%}'.format)
    html+=f'<h2>{label}　{win.iloc[0].起始} 至 {win.iloc[0].结束}</h2><section>'+show.to_html(escape=False,border=0)+'</section>'
html+='<details><summary>展开各策略回撤和交易次数</summary><section>'+df.to_html(index=False,border=0,formatters={k:'{:.2%}'.format for k in ['累计收益','最大回撤']})+'</section></details>'
save('策略比较.html',html)
