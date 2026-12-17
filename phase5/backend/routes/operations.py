from collections import Counter
from datetime import timedelta
from flask import Blueprint, g, request
from utils import auth_required, db, now, ok, body, clean_text
from routes.analytics import mean_minutes, norm, ACTIVE

bp = Blueprint('operations', __name__, url_prefix='/api')

@bp.get('/analytics/report')
@auth_required()
def report():
    try: days = max(1,min(365,int(request.args.get('days',30))))
    except ValueError: days = 30
    since = now()-timedelta(days=days)
    service = request.args.get('service','')
    q={'org_id':g.org_id,'created_at':{'$gte':since}}
    if service: q['service']=service
    rows=list(db().incidents.find(q).sort('created_at',1))
    resolved=[i for i in rows if i.get('resolved_at') and i['status'] in ('Resolved','Closed')]
    patterns=Counter((i['service'],norm(i.get('root_cause'))) for i in resolved if norm(i.get('root_cause')))
    n=sum(patterns.values())
    def counts(values): return [{'name':k,'count':v} for k,v in Counter(values).most_common()]
    # Feedback and memory totals are organization-wide, explicitly separate from incident filters.
    org={'org_id':g.org_id}
    votes=list(db().feedback.find({**org,'recommendation_id':{'$exists':True}}))
    runbooks=list(db().runbooks.find(org,{'title':1,'success_count':1,'failure_count':1}))
    trend={}
    for i in rows:
        d=i['created_at'].date().isoformat(); t=trend.setdefault(d,{'date':d,'created':0,'resolved':0}); t['created']+=1; t['resolved']+=int(i in resolved)
    return ok({'total':len(rows),'resolved':len(resolved),'mttr':mean_minutes((i['created_at'],i.get('resolved_at')) for i in resolved),'mtta':mean_minutes((i['created_at'],i.get('acknowledged_at')) for i in rows),'recurrence':round(100*(n-len(patterns))/n,1) if n else None,'services':counts(i['service'] for i in rows),'severity':counts(i['severity'] for i in rows),'causes':counts(norm(i.get('root_cause')) for i in resolved if norm(i.get('root_cause'))),'trend':list(trend.values()),'feedback':counts(v.get('rating','Unknown') for v in votes),'runbooks':runbooks,'memory_retrievals':sum(m.get('usage_count',0) for m in db().incident_memories.find(org,{'usage_count':1})),'rows':[{k:i.get(k) for k in ('incident_id','title','service','severity','status','created_at','resolved_at','root_cause')} for i in rows]})

@bp.get('/service-health')
@auth_required()
def health():
    items=[]
    for s in db().services.find({'org_id':g.org_id}).sort('name',1):
        recent=list(db().incidents.find({'org_id':g.org_id,'service':s['name']},{'title':1,'status':1,'severity':1,'incident_id':1}).sort('created_at',-1).limit(5))
        active=list(db().incidents.find({'org_id':g.org_id,'service':s['name'],'status':{'$in':list(ACTIVE)}}))
        level=3 if any(i['severity']=='P1' for i in active) else 2 if any(i['severity']=='P2' for i in active) else 1 if active else 0
        items.append({'name':s['name'],'status':['Operational','Degraded','Partial outage','Major outage'][level],'uptime':[99.99,99.5,97.5,90][level],'latency':[85,250,650,1500][level],'error_rate':[0.1,1.2,5,20][level],'active':len(active),'recent':recent})
    return ok({'simulated':True,'items':items})

@bp.get('/notifications')
@auth_required()
def notifications():
    org={'org_id':g.org_id}; user=str(g.user['_id']); items=[]
    def add(key,title,message,path,ts): items.append({'key':key,'title':title,'message':message,'path':path,'created_at':ts})
    for i in db().incidents.find(org):
        ref=str(i['_id']); path='/incidents/'+ref
        if i['severity']=='P1' and i['status'] in ACTIVE: add('critical:'+ref,'Critical incident',i['title'],path,i['created_at'])
        if i.get('assigned_to')==user and i['status'] in ACTIVE: add('assigned:'+ref,'Assigned to you',i['title'],path,i.get('updated_at',i['created_at']))
        if i['status'] in ('Resolved','Closed') and not db().postmortems.find_one({**org,'incident_ref':i['_id'],'status':'approved'}): add('postmortem:'+ref,'Pending post-mortem',i['title'],'/postmortems',i.get('resolved_at') or i['created_at'])
    for e in db().incident_timelines.find({**org,'type':{'$in':['status','status_change','ai_recommendation','resolution']}}).sort('created_at',-1).limit(100):
        add('event:'+str(e['_id']),'Incident activity',e['message'],'/incidents/'+str(e['incident_id']),e['created_at'])
    for r in db().runbooks.find({**org,'status':'outdated'}): add('runbook:'+str(r['_id']),'Outdated runbook',r['title'],'/runbooks',r.get('updated_at') or now())
    read={r['key'] for r in db().notifications.find({**org,'user_id':user})}
    for i in items: i['read']=i['key'] in read
    items.sort(key=lambda i:i['created_at'],reverse=True)
    return ok({'items':items,'unread':sum(not i['read'] for i in items)})

@bp.post('/notifications/read')
@auth_required()
def mark_read():
    key=clean_text(body().get('key'),200)
    if key: db().notifications.update_one({'org_id':g.org_id,'user_id':str(g.user['_id']),'key':key},{'$set':{'read_at':now()}},upsert=True)
    return ok({'ok':True})
