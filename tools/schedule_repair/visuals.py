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
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
def head(f,x,t,h): 
    f.text(.02,.925,t,size=17,weight='bold',va='center');f.legend(handles=h,loc='center right',bbox_to_anchor=(.985,.925),ncol=3,frameon=False,fontsize=11.5,handlelength=1.3,columnspacing=1.6)
def manpower(W,A,half):
    W=[w for w in W if w[0]>=D.date(2026,4,1)];dt=[w[0] for w in W];b=[w[1]/50 for w in W];o=[w[2]/50 for w in W];t=[d for d in dt if d in A];a=[A[d]/50 for d in t]
    f,x=plt.subplots(figsize=(11,5.2));f.subplots_adjust(left=.05,right=.985,top=.84,bottom=.12)
    for y,c in((b,BL),(o,OR)):
        x.bar(dt,y,width=6.5,color=c,alpha=.34,lw=0);q,s=smooth(y);x.plot([md.date2num(dt[0])+7*v for v in q],s,color=c,lw=2.8,solid_capstyle='round')
    x.plot(t,a,color='white',lw=5);x.plot(t,a,color=INK,lw=2.8)
    for y in(b,o):
        k=int(np.argmax(y));x.text(dt[k]-D.timedelta(14 if y is b else 0),y[k]+(2 if y is b else 14),f'{y[k]:.0f}',ha='right' if y is b else 'center',weight='bold',size=14)
    x.set_ylim(0,660);x.set_yticks(range(0,601,200));x.grid(axis='y',color=GR);x.tick_params(length=0);x.set_xlim(dt[0]-D.timedelta(5),dt[-1]+D.timedelta(5));x.xaxis.set_major_locator(md.MonthLocator(interval=2));x.xaxis.set_major_formatter(md.DateFormatter('%b %y'))
    head(f,x,'Manpower Progression vs Baseline',[Patch(color=BL,label='Baseline'),Patch(color=OR,label='October plan'),Line2D([],[],color=INK,lw=2.8,label='Actual')]);sv(f,'manpower')
def hours(W,A):
    dt=[w[0] for w in W];b,o=np.cumsum([w[1] for w in W])/1e3,np.cumsum([w[2] for w in W])/1e3;t=[d for d in dt if d in A];a=np.cumsum([A[d] for d in t])/1e3
    f,x=plt.subplots(figsize=(11,4.5));f.subplots_adjust(left=.05,right=.92,top=.82,bottom=.12)
    x.plot(dt,b,color=BL,lw=2.8);x.plot(dt,o,color=OR,lw=2.8);x.plot(t,a,color=INK,lw=3.4)
    for q,y,v in((dt[-1],b[-1],'605,695'),(dt[-1],o[-1],'766,598'),(t[-1],a[-1],'96,176')):x.text(q+D.timedelta(9),y,v,va='center',weight='bold',size=12)
    x.set_ylim(0,810);x.set_yticks(range(0,801,200));x.set_yticklabels([f'{v}k' if v else '0' for v in range(0,801,200)]);x.grid(axis='y',color=GR);x.tick_params(length=0);x.set_xlim(D.date(2026,4,1),dt[-1]);x.xaxis.set_major_locator(md.MonthLocator(interval=2));x.xaxis.set_major_formatter(md.DateFormatter('%b %y'))
    head(f,x,'Total Hours Used vs Baseline',[Line2D([],[],color=c,lw=3,label=l) for c,l in((BL,'Baseline'),(OR,'October plan'),(INK,'Actual'))]);sv(f,'hours')
def delays(X):
    p=D.date.fromisoformat;n=len(X);f,x=plt.subplots(figsize=(11,7));f.subplots_adjust(left=.245,right=.985,top=.89,bottom=.05)
    for k,(l,a,b) in enumerate(X):
        a,b=p(a),p(b);y=n-k;x.plot([a,b],[y,y],color='#CFCFCF',lw=5,solid_capstyle='round',zorder=1);x.plot(a,y,'o',ms=11,color=BL,mec='white',mew=1.5,zorder=3);x.plot(b,y,'o',ms=11,color=OR,mec='white',mew=1.5,zorder=3)
        x.text(-.012,y,l,ha='right',va='center',size=11,transform=x.get_yaxis_transform())
    x.set_yticks([]);x.set_ylim(.4,n+.6);x.set_xlim(D.date(2026,2,10),D.date(2027,12,15));x.xaxis.set_major_locator(md.MonthLocator(bymonth=(3,6,9,12)));x.xaxis.set_major_formatter(md.DateFormatter('%b %y'));x.grid(axis='x',color=GR);x.tick_params(length=0);x.spines['bottom'].set_visible(False)
    head(f,x,'Schedule Dates: February vs October',[Line2D([],[],marker='o',ls='',ms=11,color=c,label=l) for c,l in((BL,'February'),(OR,'October'))]);sv(f,'delays')
def rooms(rs):
    ms=[(2026,m) for m in range(6,13)]+[(2027,1),(2027,2)];f,x=plt.subplots(figsize=(11,4.8));f.subplots_adjust(left=.045,right=.985,top=.82,bottom=.11);i=np.arange(len(ms))
    for r,c,o in((rs[0],BL,-.2),(rs[1],OR,.2)):
        w=Counter((v.year,v.month) for _,v in r);x.bar(i+o,[w[m] for m in ms],width=.38,color=c,lw=0)
    x.set_xticks(i);x.set_xticklabels([D.date(y,m,1).strftime('%b %y') for y,m in ms],size=11.5);x.set_yticks(range(0,26,5));x.set_ylim(0,25);x.grid(axis='y',color=GR);x.tick_params(length=0)
    head(f,x,'Rooms Starting per Month',[Patch(color=BL,label='February'),Patch(color=OR,label='October plan')]);sv(f,'rooms')
def codes(R):
    n=len(R);f,x=plt.subplots(figsize=(10,6.2));f.subplots_adjust(left=.27,right=.95,top=.88,bottom=.03)
    for k,(l,b,u) in enumerate(R):
        y=n-k;ov=u>b;x.barh(y,b,height=.62,color='#D3E3F8',lw=0);x.barh(y,u,height=.62 if not ov else .34,color=OR if ov else BL,lw=0)
        x.text(-1000,y,l,ha='right',va='center',size=11);x.text(max(b,u)+900,y,'<1%' if u/b<.005 else f'{u/b:.0%}',va='center',size=11,weight='bold' if ov else 'normal')
    x.set_xlim(0,100000);x.set_ylim(.4,n+.6);x.axis('off');head(f,x,'Hours Used vs Budget',[Patch(color='#D3E3F8',label='Budget'),Patch(color=BL,label='Used'),Patch(color=OR,label='Over budget')]);sv(f,'codes')
