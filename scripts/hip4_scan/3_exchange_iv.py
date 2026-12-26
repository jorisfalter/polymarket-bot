import yfinance as yf,json,datetime as D
out={}
for t in('SPY','GLD','USO'):
    k=yf.Ticker(t);s=float(k.history(period='5d')['Close'].iloc[-1]);print(t,s,k.options[:6])
    for e in [x for x in k.options if '2026-12-30'<=x<='2027-01-05'][:3]:
        c=k.option_chain(e);r=[]
        for df,sg in((c.puts,-1),(c.calls,1)):
            for _,q in df.iterrows():
                m=q.strike/s-1
                if abs(m)<.07 and m*sg>0 and q.bid>0 and q.ask>0:r.append((round(float(m),4),float(q.bid+q.ask)/2,float(q.strike)))
        out.setdefault(t,{})[e]={'s':s,'q':r}
json.dump(out,open('/tmp/iv.json','w'));print({t:{e:len(v['q']) for e,v in x.items()} for t,x in out.items()})
