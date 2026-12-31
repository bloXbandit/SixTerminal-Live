import re,sys
f=sys.argv[1];r=open(f,encoding='utf-8').read()
ids={t:i for i,t in re.findall(r'(?s)<UDFType>.*?<ObjectId>(\d+)</ObjectId>.*?<Title>([^<]*)',r)}
for t,n in(('Comments','579'),('Number of Electricians','129')):
    o=ids[t];r=re.sub(r'(?s)<UDFType>.*?</UDFType>',lambda m:m.group(0).replace(f'<ObjectId>{o}<',f'<ObjectId>{n}<') if f'<Title>{t}<' in m.group(0) else m.group(0),r)
    print(t,o,'->',n,r.count(f'<TypeObjectId>{o}<'));r=r.replace(f'<TypeObjectId>{o}<',f'<TypeObjectId>{n}<')
open(f,'w',encoding='utf-8').write(r)
