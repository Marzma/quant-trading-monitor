"""Daily signal queue. Delivery is handled by the scheduled task."""
from watch import parse, save, pd, json, Path, sys, now, symbols
from settings import rules
assert set(rules)==set(symbols)
def signals(s,r):
    if r=='MACD':
        ema=lambda x,n:x.ewm(span=n,adjust=False).mean()
        a=ema(s,12)-ema(s,26)
        b=ema(a,9)
        v={'DIF':a,'DEA':b}
        enter,exit=a>b,a<b
    elif r=='RSI':
        d=s.diff()
        smooth=lambda x:x.ewm(alpha=1/14,adjust=False).mean()
        a=100*smooth(d.clip(lower=0))/smooth(d.abs())
        v={'RSI14':a}
        enter,exit=a<30,a>=50
    elif r=='BB':
        a=s.rolling(20).mean()
        b=a-2*s.rolling(20).std()
        v={'MA20':a,'lower':b}
        enter,exit=s<b,s>=a
    elif r=='BREAK':
        a=s.shift().rolling(10).max()
        b=s.shift().rolling(5).min()
        v={'prior10High':a,'prior5Low':b}
        enter,exit=s>a,s<b
    else:
        i,j=map(int,r[2:].split('-'))
        a,b=s.rolling(i).mean(),s.rolling(j).mean()
        v={'MA'+str(i):a,'MA'+str(j):b}
        enter,exit=a>=b,a<b
    valid=pd.DataFrame(v).notna().all(axis=1)
    return pd.DataFrame(v),enter&valid,exit&valid

def history(s,mask):
    result={}
    for m in (3,6,12):
        data=[]
        for i in mask.to_numpy().nonzero()[0]+1:
            if i>=len(s): continue
            j=s.index.searchsorted(s.index[i]+pd.DateOffset(months=m))
            if j>=len(s): continue
            path=s.iloc[i:j+1]
            data.append((path.iloc[-1]/path.iloc[0]-1,(path/path.cummax()-1).min()))
        if data:
            d=pd.DataFrame(data)
            result[str(m)]=[len(d),*[round(float(x)*100,2) for x in ((d[0]>0).mean(),d[0].median(),d[1].min())]]
        else: result[str(m)]=[0]
    return result

def scan(n,r,s,state):
    key=n+'-'+r
    old=state.get(key)
    f,buy,sell=signals(s,r)
    if len(s)<210 or f.iloc[-1].isna().any(): raise ValueError('Insufficient data')
    if old and pd.Timestamp(old['day']) not in s.index: raise ValueError('Previous session missing')
    position=pd.Series(float('nan'),index=s.index).mask(buy,1).mask(sell,0).ffill()
    changes=position.diff()
    held=old['held'] if old else False
    for dt in (s.index[s.index>pd.Timestamp(old['day'])] if old else s.index):
        new=True if buy[dt] else False if sell[dt] else held
        if old and new!=held:
            eid=n+'-'+r+'-'+str(dt.date())
            action=('Entry watch','Exit watch')
            event=dict(symbol=n,rule=r,day=str(dt.date()),action=action[0 if new else 1],
                       currency='GBP' if n.endswith('.L') else 'USD',close=round(float(s[dt]),4),
                       values=f.loc[dt].round(6).to_dict(),
                       history=history(s.loc[:dt],changes.loc[:dt].eq(1 if new else -1)))
            if eid not in state['sent']: state['queue'].setdefault(eid,event)
        held=new
    state[key]=dict(day=str(s.index[-1].date()),held=held)

def main():
    file=Path('daily/alerts.json')
    state=json.loads(file.read_text()) if file.exists() else {'queue':{},'sent':{}}
    if len(sys.argv)==4 and sys.argv[1]=='--sent':
        key,msg=sys.argv[2:]
        state['sent'][key]=dict(event=state['queue'].pop(key),message_id=msg)
    elif len(sys.argv)==1:
        for n,rs in rules.items():
            try:
                s=parse(Path('daily',n+'.json').read_bytes(),n).dropna()
                for r in rs: scan(n,r,s,state)
                print(n,s.index[-1].date(),*rs)
            except Exception as exc: print(n,'Check failed',type(exc).__name__,str(exc))
    else: sys.exit('Invalid arguments')
    save(file,json.dumps(state,ensure_ascii=False,indent=2))
    print('Pending notifications',json.dumps(state['queue'],ensure_ascii=False))
if __name__=='__main__': main()
