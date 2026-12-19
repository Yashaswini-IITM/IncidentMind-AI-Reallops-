import os
import json
from flask import current_app
from services.hindsight_memory import save_incident
from flask import Blueprint, g, request
from utils import db, now, ok, body, clean_text, oid, auth_required, ApiError, audit
from routes.incidents import get_or_404, add_event
from services import memory
from services.redact import redact

bp = Blueprint('learning', __name__, url_prefix='/api')
W = ('admin','engineer')
FIELDS = ('title','services','description','prerequisites','troubleshooting_steps','resolution','verification_steps','rollback','risk')
REPORT = ('summary','impact','timeline','root_cause','resolution','worked','failed','lessons','prevention','action_items','owners')

def get(collection, ident):
    d = db()[collection].find_one({'_id':oid(ident),'org_id':g.org_id})
    if not d: raise ApiError('Not found',404)
    return d

def fields(data, names):
    return {k:redact(clean_text(data[k],6000)) for k in names if k in data}

@bp.get('/runbooks')
@auth_required()
def runbooks():
    return ok({'items':list(db().runbooks.find({'org_id':g.org_id}).sort('updated_at',-1).limit(200))})

@bp.post('/runbooks')
@auth_required(*W)
def create_runbook():
    d=fields(body(),FIELDS)
    if not d.get('title') or not d.get('resolution'): raise ApiError('Title and resolution required',422)
    d.update(org_id=g.org_id,author=g.user['name'],version=1,status='draft',success_count=0,failure_count=0,created_at=now(),updated_at=now())
    db().runbooks.insert_one(d); audit('runbook.create','runbook',d['_id']); return ok(d,201)

@bp.get('/runbooks/<ident>')
@auth_required()
def read_runbook(ident): return ok(get('runbooks',ident))

@bp.put('/runbooks/<ident>')
@auth_required(*W)
def edit_runbook(ident):
    old=get('runbooks',ident); data=body(); d=fields(data,FIELDS)
    if any(k in d and not d[k] for k in ('title','resolution')): raise ApiError('Title and resolution required',422)
    status=data.get('status','draft' if d else old['status'])
    if status not in ('draft','verified','outdated'): raise ApiError('Invalid status',422)
    db().runbook_versions.insert_one({'org_id':g.org_id,'runbook_id':old['_id'],'snapshot':old,'created_at':now()})
    d.update(status=status,updated_at=now(),version=old['version']+1)
    if status=='verified': d['last_verified_at']=now()
    db().runbooks.update_one(
        {'_id': old['_id'], 'org_id': g.org_id},
        {'$set': d}
    )

    audit('runbook.update', 'runbook', ident)

    updated = get('runbooks', ident)
    memory_saved = False

    if updated['status'] == 'verified':
        memory_saved = retain_learning(
            "verified_runbook",
            {
                "runbook_id": str(updated["_id"]),
                "version": updated["version"],
                "title": updated.get("title"),
                "service": updated.get("services"),
                "description": updated.get("description"),
                "prerequisites": updated.get("prerequisites"),
                "troubleshooting_steps": updated.get("troubleshooting_steps"),
                "resolution": updated.get("resolution"),
                "verification_steps": updated.get("verification_steps"),
                "rollback": updated.get("rollback"),
                "risk": updated.get("risk"),
                "status": "verified"
            }
        )

    return ok({
        **updated,
        "memory_saved": memory_saved
    })


@bp.delete('/runbooks/<ident>')
@auth_required('admin')
def archive_runbook(ident):
    d=get('runbooks',ident); db().runbooks.update_one({'_id':d['_id']},{'$set':{'status':'outdated','updated_at':now()}}); return ok({'status':'outdated'})

@bp.post('/ai/feedback')
@auth_required(*W)
def feedback():
    data=body(); rec=get('ai_recommendations',data.get('recommendation_id')); rating=data.get('rating')
    if rating not in ('Helpful','Not helpful','Successful','Unsuccessful','Partially successful'): raise ApiError('Invalid rating',422)
    key={'org_id':g.org_id,'recommendation_id':rec['_id'],'user_id':g.user['_id']}
    db().feedback.update_one(key,{'$set':{'rating':rating,'comment':redact(clean_text(data.get('comment'),2000)),'updated_at':now(),'similar_ids':rec.get('similar_ids',[])}},upsert=True)
    audit('ai.feedback', 'recommendation', rec['_id'])

    memory_saved = retain_learning(
        "engineer_feedback",
        {
            "recommendation_id": str(rec["_id"]),
            "incident_id": rec.get("incident_id"),
            "query": rec.get("query"),
            "rating": rating,
            "comment": data.get("comment", ""),
            "related_incidents": rec.get("similar_ids", []),
            "evidence_type": "Engineer-reported feedback",
            "verification": "Not a verified resolution"
        }
    )

    return ok({
        "saved": True,
        "memory_saved": memory_saved
    })


@bp.post('/runbooks/<ident>/feedback')
@auth_required(*W)
def runbook_feedback(ident):
    r=get('runbooks',ident); data=body(); inc=get_or_404(data.get('incident_id')); rating=data.get('rating')
    if rating not in ('Successful','Unsuccessful'): raise ApiError('Invalid rating',422)
    key={'org_id':g.org_id,'runbook_id':r['_id'],'incident_ref':inc['_id'],'user_id':g.user['_id']}
    db().feedback.update_one(key,{'$set':{'rating':rating,'updated_at':now()}},upsert=True)
    q={'org_id':g.org_id,'runbook_id':r['_id']}
    db().runbooks.update_one({'_id':r['_id']},{'$set':{'success_count':db().feedback.count_documents({**q,'rating':'Successful'}),'failure_count':db().feedback.count_documents({**q,'rating':'Unsuccessful'})}})
    db().incidents.update_one(
        {'_id': inc['_id']},
        {'$addToSet': {'runbooks': r['_id']}}
    )

    memory_saved = retain_learning(
        "runbook_feedback",
        {
            "runbook_id": str(r["_id"]),
            "runbook_version": r.get("version"),
            "runbook_title": r.get("title"),
            "incident_id": inc.get("incident_id"),
            "service": inc.get("service"),
            "root_cause": inc.get("root_cause"),
            "runbook_resolution": r.get("resolution"),
            "rating": rating,
            "evidence_type": "Engineer-reported runbook outcome"
        }
    )

    return ok({
        "saved": True,
        "memory_saved": memory_saved
    })


@bp.get('/postmortems')
@auth_required()
def reports(): return ok({'items':list(db().postmortems.find({'org_id':g.org_id}).sort('updated_at',-1).limit(200))})

@bp.post('/postmortems/generate')
@auth_required(*W)
def generate():
    inc=get_or_404(body().get('incident_id'))
    if inc['status'] not in ('Resolved','Closed'): raise ApiError('Resolve incident first',422)
    key={'org_id':g.org_id,'incident_ref':inc['_id']}; existing=db().postmortems.find_one(key)
    if existing: return ok(existing)
    timeline=list(db().incident_timelines.find({'org_id':g.org_id,'incident_id':inc['_id']}).sort('created_at',1))
    d={**key,'incident_id':inc['incident_id'],'title':inc['title'],'status':'draft','created_at':now(),'updated_at':now(), 'summary':inc.get('description',''),'impact':inc.get('business_impact',''),'timeline':'\n'.join(str(x.get('created_at',''))+' '+str(x.get('message',x.get('description',''))) for x in timeline),'root_cause':inc.get('root_cause',''),'resolution':inc.get('successful_resolution',''),'worked':inc.get('troubleshooting_steps',''),'failed':inc.get('failed_attempts',''),'lessons':'','prevention':'','action_items':'','owners':''}
    d.update(fields(d,REPORT)); db().postmortems.insert_one(d); return ok(d,201)

@bp.put('/postmortems/<ident>')
@auth_required(*W)
def edit_report(ident):
    r=get('postmortems',ident)
    if r['status']=='approved': raise ApiError('Approved report is immutable',409)
    db().postmortems.update_one({'_id':r['_id'],'status':'draft'},{'$set':{**fields(body(),REPORT),'updated_at':now()}}); return ok(get('postmortems',ident))

@bp.post('/postmortems/<ident>/approve')
@auth_required(*W)
def approve(ident):
    r=get('postmortems',ident); inc=get_or_404(r['incident_ref'])
    if r['status']=='approved': return ok(r)
    if not r.get('root_cause') or not r.get('resolution'): raise ApiError('Root cause and resolution required',422)
    if inc['status'] not in ('Resolved','Closed'): raise ApiError('Incident must remain resolved',409)
    db().incidents.update_one({'_id':inc['_id']},{'$set':{'root_cause':r['root_cause'],'successful_resolution':r['resolution'],'failed_attempts':r.get('failed',''),'postmortem_lessons': '\n'.join(r.get(k,'') for k in ('lessons','prevention','action_items')),'postmortem_id':r['_id']}})
    memory.sync_org(g.org_id)
    db().postmortems.update_one({'_id':r['_id']},{'$set':{'status':'approved','approved_by':g.user['name'],'approved_at':now(),'updated_at':now()}})
    add_event(
        inc['_id'],
        'postmortem',
        'Post-mortem approved and memory refreshed'
    )

    audit('postmortem.approve', 'postmortem', ident)

    approved = get('postmortems', ident)

    memory_saved = retain_learning(
        "approved_postmortem",
        {
            "incident_id": approved.get("incident_id"),
            "title": approved.get("title"),
            "service": inc.get("service"),
            "summary": approved.get("summary"),
            "impact": approved.get("impact"),
            "root_cause": approved.get("root_cause"),
            "resolution": approved.get("resolution"),
            "worked": approved.get("worked"),
            "failed": approved.get("failed"),
            "lessons": approved.get("lessons"),
            "prevention": approved.get("prevention"),
            "action_items": approved.get("action_items"),
            "status": "approved"
        }
    )

    return ok({
        **approved,
        "memory_saved": memory_saved
    })


def retain_learning(event_type, content):
    demo_org = os.getenv(
        "HINDSIGHT_DEMO_ORG_ID", ""
    ).strip()

    if not demo_org or str(g.org_id) != demo_org:
        return False

    try:
        payload = {
            "learning_type": event_type,
            "content": {
                k: redact(str(v or ""))
                for k, v in content.items()
            }
        }

        save_incident(json.dumps(payload))
        return True

    except Exception:
        current_app.logger.warning(
            "Hindsight learning retention failed"
        )
        return False
