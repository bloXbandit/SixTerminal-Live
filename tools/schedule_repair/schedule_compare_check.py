import openpyxl,json,collections,datetime as D,sys
S='/tmp/claude-0/s/872804745886/scratchpad/'
wb=openpyxl.load_workbook(S+''+(sys.argv[1] if len(sys.argv)>1 else 'pbi/Schedule_Compare.xlsx'),data_only=True,read_only=True)
A=collections.defaultdict(float);H=collections.defaultdict(float);n=collections.Counter();err=0;tags=collections.defaultdict(collections.Counter);ids=collections.defaultdict(set)
for r in wb['Weekly'].iter_rows(min_row=2,max_col=19,values_only=True):
    if any(isinstance(x,str) and x.startswith('#') for x in r):err+=1
    if r[0]=='Unused' or not r[0]:continue
    w=r[1].date();n[r[0]]+=1;A[r[0],w]+=r[16] or 0;H[r[0]]+=r[10] or 0;ids[r[0]].add(r[2])
    for i,k in((4,'Phase'),(5,'Area'),(7,'Work Type'),(17,'Basis')):tags[r[0],k][r[i]]+=1
print('errors',err,dict(n),{k:round(v) for k,v in H.items()})
for s,f in(('Baseline','feb'),('Prior Update','oct')):
    O=json.load(open(S+f'work/{f}.json'));E=collections.defaultdict(float)
    for k,o in O.items():
        if k not in ids[s]:continue
        a,b=map(D.date.fromisoformat,(o['s'],o['f']))
        while a<=b:
            if a.weekday()<5:E[a+D.timedelta(6-a.weekday())]+=1
            a+=D.timedelta(1)
    bad=[(w,E[w],A[s,w]) for w in set(E)|{w for q,w in A if q==s} if abs(E[w]-A[s,w])>.01]
    print(s,'activities',len(ids[s]),'activity days check',sum(E.values()),sum(v for (q,w),v in A.items() if q==s),'weeks off',len(bad),bad[:3])
    for k in('Phase','Area','Work Type','Basis'):print('  ',k,dict(tags[s,k].most_common(16)))
for r in wb['Settings'].iter_rows(min_row=1,max_row=14,max_col=2,values_only=True):print(r)
for r in wb['Preview'].iter_rows(min_row=3,max_row=8,max_col=6,values_only=True):print(r)
for r in wb['Preview'].iter_rows(min_row=34,max_row=100,max_col=5,values_only=True):
    if isinstance(r[0],str) or r[0].day<8:print(r)
print([[c for c in r if c not in(None,'')] for r in wb['Lists'].iter_rows(max_row=30,max_col=5,values_only=True)][:20])
