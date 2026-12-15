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
    rules={'持有':x>0,'双均线':m>=x.rolling(50).mean(),'MACD':macd>ema(macd,9),'RSI':revert(rsi<30,rsi>=50),'布林带':revert(x<m-2*sd,x>=m)}
    import numpy as np
    rules['5/20']=x.rolling(5).mean()>m
    rules['10日突破']=revert(x>x.shift().rolling(10).max(),x<x.shift().rolling(5).min())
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
            for kind in (['持有'] if rule=='持有' else ['跟随','等待']):
                z=pos[i:j].copy()
                if kind=='等待':
                    z[:]=0
                    future=buys[(buys>=i)&(buys<j)]
                    if len(future): z[future[0]-i:]=1
                trades=np.abs(np.diff(z,prepend=0,append=0))
                returns=p.values[i+1:j+1]/p.values[i:j]-1
                curve=np.r_[1,(1+returns*z)].cumprod()*.9985**trades.cumsum()
                dd=(curve/np.maximum.accumulate(np.r_[1,curve])[1:]-1).min()
                base=p.iloc[j]/p.iloc[i]*.9985**2-1
                if kind=='持有': assert abs(curve[-1]-1-base)<1e-8
                rows.append([n,kind,rule,idx[i].date(),idx[j].date(),curve[-1]-1,dd,base,trades.sum()])
df=pd.DataFrame(rows,columns='代码 模式 规则 开始 结束 收益 回撤 基准 交易次数'.split())
df['超额']=df.收益-df.基准
df['跑赢']=df.超额>1e-8
df['盈利']=df.收益>0
df['交易']=df.交易次数>0
df.to_csv('一年窗口.csv',encoding='utf-8-sig',index=False)
ev=pd.DataFrame(events,columns='代码 规则 买入 卖出 持有一年收益'.split())
ev.to_csv('信号后一年.csv',encoding='utf-8-sig',index=False)
g=df.groupby(['代码','模式','规则'],sort=False).agg(窗口=('收益','size'),中位=('收益','median'),平均=('收益','mean'),最低=('收益','min'),最深回撤=('回撤','min'),跑赢率=('跑赢','mean'),盈利率=('盈利','mean'),中位超额=('超额','median'),参与率=('交易','mean'),交易次数=('交易次数','mean')).reset_index()
g.to_csv('一年汇总.csv',index=False,encoding='utf-8-sig')
for n in symbols:
    a=g[g.代码==n]
    print(n,a.窗口.iloc[0],*[f'{r.模式}{r.规则} {r.中位:.0%}/{r.最低:.0%}/{r.最深回撤:.0%}/{r.跑赢率:.0%}' for r in [a.iloc[0]]+[a[a.模式==k].nlargest(1,'中位').iloc[0] for k in ['跟随','等待']]])
print(g[(g.跑赢率>=.6)&(g.窗口>20)].round(2).to_string(index=False))
html="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>一年策略观察</title><style>body{max-width:1100px;margin:4% auto;padding:12px;font:16px/1.65 system-ui;color:#173849}details{border-top:1px solid #c5d6db;padding:12px;overflow:auto}summary{cursor:pointer;font-weight:700}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{padding:6px;text-align:right;border-bottom:1px solid #ddd}th{background:#e3f3f2}p{max-width:900px}</style><h1>一年策略观察 · 年度比较</h1>
<p>每月首个有效交易日开始，一周年首个有效交易日结束。窗口高度重叠，样本数量因标的而异。按同一标的同一期限比较。历史排名受选股和参数影响，不代表未来收益。</p>
<p>持有＝开始即买。等待＝等下一个新买入信号后持有至统一到期，全期无信号收益为零。跟随＝按前日目标仓位进出。双均线为20/50，其他均线按标注天数；MACD 12/26/9；RSI14 低于30入、达到50出；布林带20日下轨外入、回到均线出（两倍样本标准差）；突破过去10日收盘高点入、跌破过去5日低点出。</p>
<p>Yahoo Finance 复权日线，各市场独立，剔除空值。原币信号、英镑收益，美元按 GBPUSD 换算，缺汇率最多沿用4天。前200日预热，下一有效日收盘成交，单边0.15%，到期卖出，现金无息，不另计滑点和税费。最深回撤是所有窗口内最严重的峰谷跌幅。交易次数为平均单边次数。跑赢率为严格超过直接持有的窗口比例。</p>"""
for n in symbols:
    a=g[g.代码==n].copy()
    a.loc[a.模式=='持有','跑赢率']=float('nan')
    b=ev[ev.代码==n].groupby('规则').持有一年收益.agg(['count','median','min']).rename(columns={'count':'独立入场日期数','median':'中位收益','min':'最低收益'})
    html+=f'<details><summary>{n}　{symbols[n]}　｜　直接持有中位收益 {a.iloc[0].中位:.1%}</summary>'
    html+=a.drop(columns='代码').to_html(index=False,border=0,na_rep='—',formatters={**{c:'{:.1%}'.format for c in a.columns[4:-1]},'交易次数':'{:.1f}'.format})
    html+='<h3>另算 · 新信号入场后持满一年</h3>只统计有完整一年记录的入场，各次持有期仍可能重叠。'+b.to_html(border=0,float_format='{:.1%}'.format)+'</details>'
save('一年策略.html',html)
