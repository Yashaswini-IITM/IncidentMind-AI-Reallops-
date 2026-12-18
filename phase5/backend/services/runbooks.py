from utils import db
import re

def recommend(org_id, ctx):
    words=set(re.findall(r'\w+', ' '.join(str(v) for v in ctx.values()).lower()))
    out=[]
    for r in db().runbooks.find({'org_id':org_id,'status':'verified'}):
        tokens=set(re.findall(r'\w+', ' '.join(r.get(k,'') for k in ('title','description','services','resolution')).lower()))
        overlap=len(words & tokens)/max(1,len(words | tokens))
        service=bool(ctx.get('service') and ctx['service'].lower() in r.get('services','').lower())
        if not overlap and not service: continue
        s,f=r.get('success_count',0),r.get('failure_count',0)
        out.append({**r,'relevance':round(overlap+0.4*service+0.2*(s+1)/(s+f+2),3)})
    return sorted(out,key=lambda r:r['relevance'],reverse=True)[:5]
