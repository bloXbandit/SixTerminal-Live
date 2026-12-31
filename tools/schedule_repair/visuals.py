import sys;sys.path.insert(0,'/tmp/claude-0/s/872804745886/scratchpad/repair')
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt,matplotlib.dates as md,numpy as np,datetime as D,os
from collections import Counter
V='/tmp/claude-0/s/872804745886/scratchpad/work/vis/';os.makedirs(V,exist_ok=True)
BL,OR,INK,MU,GR='#257DE0','#F47230','#191919','#595959','#E9E9E9'
plt.rcParams.update({'font.family':['Arial','Liberation Sans','DejaVu Sans'],'font.size':10.5,'text.color':INK,'axes.edgecolor':'#BFBFBF','xtick.color':MU,'ytick.color':MU,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.axisbelow':True})
def sv(f,n):f.savefig(V+n+'.png',dpi=200,facecolor='white');plt.close(f)
def smooth(y,s=1.7):
    y=np.array(y,float);i=np.arange(len(y));x=np.linspace(0,len(y)-1,len(y)*8);k=np.exp(-.5*((x[:,None]-i)/s)**2);return x,(k*y).sum(1)/k.sum(1)
mon=lambda a,iv=1:(a.xaxis.set_major_locator(md.MonthLocator(interval=iv)),a.xaxis.set_major_formatter(md.DateFormatter('%b\n%Y' if iv>1 else '%b')))
def manpower(W,A,half):
    W=[w for w in W if w[0]>=D.date(2026,4,1)];dt=[w[0] for w in W];b=[w[1]/50 for w in W];o=[w[2]/50 for w in W];t=[d for d in dt if d in A];a=[A[d]/50 for d in t]
    f,(x,z)=plt.subplots(2,1,figsize=(11,6.6),sharex=True,gridspec_kw={'height_ratios':[3.3,1],'hspace':.13,'left':.055,'right':.985,'top':.89,'bottom':.09})
    f.text(.055,.945,'The work moved later and the peak got bigger',size=17,weight='bold')
    for y,c in((b,BL),(o,OR)):
        x.bar(dt,y,width=6.5,color=c,alpha=.34,lw=0);q,s=smooth(y);x.plot([md.date2num(dt[0])+7*v for v in q],s,color=c,lw=2.6,solid_capstyle='round')
    x.plot(t,a,color='white',lw=5);x.plot(t,a,color=INK,lw=2.6)
    for h,c,al,tx in((half[1],BL,'right','Half the hours\n'),(half[2],OR,'left','Half the hours\n')):
        x.plot([h,h],[0,655],color=c,lw=1.6,ls=(0,(4,3)));x.text(h+D.timedelta(-5 if al=='right' else 5),655,tx+f'{h.month}/{h.day}/{h:%y}',ha=al,va='top',size=10)
    x.annotate('',(half[2],690),(half[1],690),arrowprops=dict(arrowstyle='-|>',color=INK,lw=1.8,shrinkA=0,shrinkB=0));x.text(half[1]+(half[2]-half[1])/2,700,f'{(half[2]-half[1]).days} days later',ha='center',va='bottom',weight='bold',size=12)
    i,j=int(np.argmax(b)),int(np.argmax(o))
    x.annotate('Baseline peak\n399 workers',(dt[i],b[i]),(D.date(2026,8,30),470),ha='center',size=11,weight='bold',arrowprops=dict(arrowstyle='-',color=MU,lw=.9,shrinkB=3))
    x.annotate('October plan peak\n588 workers',(dt[j],o[j]),(D.date(2027,5,9),545),ha='center',size=11,weight='bold',arrowprops=dict(arrowstyle='-',color=MU,lw=.9,shrinkB=3))
    x.annotate('Actual\n171 workers 12/6/26',(t[-1],a[-1]),(D.date(2026,6,14),205),ha='center',size=11,weight='bold',arrowprops=dict(arrowstyle='-',color=MU,lw=.9,shrinkB=3,relpos=(1,.5)))
    x.set_ylim(0,745);x.set_yticks(range(0,601,100));x.grid(axis='y',color=GR);x.tick_params(length=0);x.set_ylabel('Workers per week',color=MU)
    ds=[p-q for p,q in zip(o,b)];z.bar(dt,ds,width=6,color=[OR if v>0 else BL for v in ds]);z.axhline(0,color='#8C8C8C',lw=.8);z.set_ylim(-265,330);z.set_yticks([]);z.tick_params(length=0)
    z.text(D.date(2027,5,30),215,'More workers than the baseline',size=10.5,weight='bold');z.text(D.date(2026,4,5),-215,'Fewer workers than the baseline',size=10.5,weight='bold')
    z.set_xlim(dt[0]-D.timedelta(5),dt[-1]+D.timedelta(5));z.xaxis.set_major_locator(md.MonthLocator());z.xaxis.set_major_formatter(md.ConciseDateFormatter(md.MonthLocator(),formats=['%b\n%Y','%b','%d','','',''],zero_formats=['','%b\n%Y','','','',''],show_offset=False));sv(f,'manpower')
def hours(W,A):
    dt=[w[0] for w in W];b,o=np.cumsum([w[1] for w in W])/1e3,np.cumsum([w[2] for w in W])/1e3;t=[d for d in dt if d in A];a=np.cumsum([A[d] for d in t])/1e3;L=t[-1];i=dt.index(L)
    f,x=plt.subplots(figsize=(11,4.5));f.subplots_adjust(left=.055,right=.89,top=.85,bottom=.13);f.text(.055,.92,'We used 96k hours. October plan expected 149k by 12/6.',size=16,weight='bold')
    x.fill_between(dt,b,o,where=o>b,color=OR,alpha=.13,lw=0,interpolate=True);x.plot(dt,b,color=BL,lw=2.6);x.plot(dt,o,color=OR,lw=2.6);x.plot(t,a,color=INK,lw=3.4)
    for y,s in((b[-1],'Baseline\n605,695'),(o[-1],'October plan\n766,598')):x.text(dt[-1]+D.timedelta(8),y,s,va='center',weight='bold',size=11)
    x.plot([L,L],[a[-1],b[i]],color=MU,lw=1,ls=':')
    for y,c in((b[i],BL),(o[i],OR),(a[-1],INK)):x.plot(L,y,'o',ms=9,color=c,mec='white',mew=1.8,zorder=5)
    x.text(L-D.timedelta(9),b[i]+6,'Baseline 292k',ha='right',va='bottom',weight='bold');x.text(L+D.timedelta(11),o[i]-8,'October plan 149k',va='center',weight='bold');x.text(L+D.timedelta(11),a[-1]-22,'Actual 96k',va='center',weight='bold')
    x.text(D.date(2027,8,22),684,'+160,903 hours',ha='center',va='center',weight='bold',size=12)
    x.set_ylim(0,810);x.set_yticks(range(0,801,200));x.set_yticklabels([f'{v}k' if v else '0' for v in range(0,801,200)]);x.grid(axis='y',color=GR);x.tick_params(length=0);x.set_xlim(D.date(2026,3,1),dt[-1]);mon(x,2);sv(f,'hours')
def delays(X):
    p=D.date.fromisoformat;n=len(X);f,x=plt.subplots(figsize=(11,7.4));f.subplots_adjust(left=.245,right=.985,top=.875,bottom=.06);f.text(.02,.945,'How far each piece moved',size=17,weight='bold')
    for k,(l,a,b) in enumerate(X):
        a,b=p(a),p(b);y=n-k;c=OR if b>a else BL
        if l.startswith('Subst'):x.axhspan(y-.5,y+.5,color='#F6F6F6',lw=0,zorder=0)
        x.plot([a,b],[y,y],color='#CFCFCF',lw=5,solid_capstyle='round',zorder=1);x.plot(a,y,'o',ms=11,color=BL,mec='white',mew=1.5,zorder=3);x.plot(b,y,'o',ms=11,color=OR,mec='white',mew=1.5,zorder=3)
        e=max(a,b);x.text(e+D.timedelta(10),y,f'{(b-a).days:+d} days' if b>a else f'{(a-b).days} days earlier',va='center',weight='bold',size=11)
        x.text(-.012,y,l,ha='right',va='center',size=11,transform=x.get_yaxis_transform())
    x.set_yticks([]);x.set_ylim(.4,n+.6);x.set_xlim(D.date(2026,2,1),D.date(2028,1,31));mon(x,2);x.grid(axis='x',color=GR);x.tick_params(length=0);x.spines['bottom'].set_visible(False)
    for u,c,s in((.245,BL,'February date'),(.40,OR,'October date')):f.text(u+.018,.9,s,size=11,va='center');f.add_artist(plt.Line2D([u+.007],[.9],marker='o',ms=10,color=c,ls=''))
    sv(f,'delays')
def rooms(rs):
    f,ax=plt.subplots(2,1,figsize=(11,5.4),sharex=True,sharey=True,gridspec_kw={'hspace':.12});f.subplots_adjust(left=.02,right=.985,top=.86,bottom=.08);f.text(.02,.93,'Every dot is one room we start',size=17,weight='bold')
    cut=D.date(2026,10,1)
    for x,r,c,h,s in((ax[0],rs[0],BL,'February','33 rooms start before October'),(ax[1],rs[1],OR,'October plan','No rooms start before October')):
        w=Counter(v-D.timedelta(v.weekday()) for _,v in r)
        for d,k in w.items():x.plot([d]*k,np.arange(k)+.6,'o',ms=13.5,color=c,mec='white',mew=1.2)
        x.plot([cut,cut],[0,9.6],color=INK,lw=1.2,ls=(0,(4,3)));x.text(D.date(2026,5,22),8.6,h,size=14,weight='bold',va='center');x.text(D.date(2026,5,22),7.2,s,size=11.5,va='center');x.set_yticks([]);x.set_ylim(0,9.8);x.tick_params(length=0)
    ax[0].text(cut+D.timedelta(3),9,'October 1',size=10,va='center');d=max(Counter(v-D.timedelta(v.weekday()) for _,v in rs[1]).items(),key=lambda q:q[1])
    ax[1].text(d[0]+D.timedelta(8),8.6,f'{d[1]} rooms in one week',size=11.5,weight='bold',va='center')
    ax[1].set_xlim(D.date(2026,5,20),D.date(2027,2,28));ax[1].xaxis.set_major_locator(md.MonthLocator());ax[1].xaxis.set_major_formatter(md.DateFormatter('%b %y'));sv(f,'rooms')
def codes(R):
    n=len(R);f,x=plt.subplots(figsize=(10,6.4));f.subplots_adjust(left=.27,right=.93,top=.88,bottom=.03);f.text(.02,.945,'Lighting is over budget. Most big codes have barely started.',size=15,weight='bold')
    for k,(l,b,u) in enumerate(R):
        y=n-k;ov=u>b;x.barh(y,b,height=.62,color='#DCE9FA',lw=0);x.barh(y,u,height=.62 if not ov else .34,color=OR if ov else BL,lw=0)
        x.text(-1000,y,l,ha='right',va='center',size=11);x.text(max(b,u)+900,y,f'{u:,.0f} of {b:,.0f}',va='center',size=10.5,weight='bold' if ov else 'normal')
    x.set_xlim(0,108000);x.set_ylim(.4,n+.6);x.axis('off');sv(f,'codes')
