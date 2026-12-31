import json,math
from collections import defaultdict
from datetime import datetime,timezone
R=json.load(open(__import__('os').environ['BT_DIR']+'/sg_res.json'));A=R['A'];B=R['R2']
f=lambda t:datetime.fromtimestamp(t,timezone.utc).strftime('%m-%d %H:%M')
def st(name,L):
    L=[x for x in L if x['win'] in (0,1) and .005<x['px']<.95]
    if not L: print(name,'n=0');return
    E=defaultdict(list)
    for x in L: E[x['ev']].append(x)
    ed=[sum(x['win']-x['px']-.01 for x in v)/len(v) for v in E.values()];m=sum(ed)/len(ed);sd=(sum((e-m)**2 for e in ed)/max(1,len(ed)-1))**.5
    roi=sum(x['win']/(x['px']+.01)-1 for x in L)/len(L)
    er=[sum(x['win']/(x['px']+.01)-1 for x in v)/len(v) for v in E.values()]
    top=sorted(er)[-1]
    d=lambda h:(lambda z:f"{100*sum(z)/len(z):+.1f}c" if z else '-')([x[h]-x['px'] for x in L if x[h] is not None])
    print(f"{name}: n={len(L)} ev={len(E)} prijs {100*sum(x['px'] for x in L)/len(L):.1f}c wint {100*sum(x['win'] for x in L)/len(L):.1f}% | per event {100*m:+.1f}c t={m/(sd/len(ed)**.5) if sd else 0:.1f} | ROI/signaal {100*roi:+.0f}% ROI/event {100*sum(er)/len(er):+.0f}% zonder beste {100*(sum(er)-top)/max(1,len(er)-1):+.0f}% | 24u {d('d24')} 72u {d('d72')}")
st('TOELOOP alle',A)
st(' nieuw>=20',[x for x in A if x['new']>=20]); st(' nieuw<20',[x for x in A if x['new']<20])
st(' aandeel nieuw>=15%',[x for x in A if x['new']/x['n']>=.15]); st(' <15%',[x for x in A if x['new']/x['n']<.15])
G={'geopolitics','iran','middle-east','israel','russia','ukraine','world','venezuela','cuba','diplomacy-ceasefire'}
U=json.load(open(__import__('os').environ['BT_DIR']+'/sg_uni.json'))
geo=lambda x:bool(set(U[x['c']]['tags'])&G)
st(' geopolitiek, Yes, nieuw>=20',[x for x in A if geo(x) and x['o']=='Yes' and x['new']>=20])
F=[x for x in B if x['age'] is not None and x['age']<=86400];O=[x for x in B if x['age'] is None or x['age']>30*86400]
print('leeftijd onbekend',sum(x['age'] is None for x in B),'negatief',sum((x['age'] or 0)<0 for x in B))
st('VERS <24u >=1000',F);st(' <1u',[x for x in F if x['age']<=3600]);st(' 1000-5000',[x for x in F if x['usd']<5000]);st(' >=5000',[x for x in F if x['usd']>=5000])
st(' prijs<=20c',[x for x in F if x['avg']<=.2]);st(' geopolitiek',[x for x in F if geo(x)]);st(' geo Yes',[x for x in F if geo(x) and x['o']=='Yes']);st(' niet geo',[x for x in F if not geo(x)])
st('OUD >30d >=1000 (controle)',O);st(' oud geo Yes',[x for x in O if geo(x) and x['o']=='Yes'])
mid=sorted(x['t'] for x in F)[len(F)//2];st(' vers 1e helft',[x for x in F if x['t']<mid]);st(' vers 2e helft',[x for x in F if x['t']>=mid])
Z=defaultdict(list)
for x in F: Z[(x['c'],x['o'])].append(x)
P=[]
for v in Z.values():
    v.sort(key=lambda x:x['t'])
    for i in range(1,len(v)):
        if v[i]['t']-v[i-1]['t']<=2*86400: P.append(v[i]);break
st('2 verse binnen 48u, zelfde uitkomst',P)
days=(max(x['t'] for x in F)-min(x['t'] for x in F))/86400;print('dagen',days,'per week vers',len(F)/days*7,'toeloop20',sum(x['new']>=20 for x in A)/days*7)
print('\nCUBA');[print(f(x['t']),x['q'][:60],x['o'],x['px'],x['win'],x.get('n'),x.get('new'),x.get('usd')) for x in A+F if 'Cuba' in x['q']]
print('\nVERSE WINNAARS');[print(f(x['t']),x['q'][:75],x['o'],x['px'],round(x['usd'])) for x in sorted(F,key=lambda x:-x['usd']/x['avg']) if x['win']==1][:0]
for x in sorted([x for x in F if x['win']==1],key=lambda x:-x['usd']/x['avg'])[:20]: print(f(x['t']),x['q'][:75],x['o'],x['px'],round(x['usd']))
print('\nTOELOOP nieuw>=20');[print(f(x['t']),x['q'][:70],x['o'],x['px'],x['win'],x['n'],x['new']) for x in sorted([x for x in A if x['new']>=20],key=lambda x:x['t'])[:45]]
