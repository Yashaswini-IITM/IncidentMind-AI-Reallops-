import hashlib
import secrets
from flask import Blueprint, g, request, current_app
from utils import auth_required, db, body, clean_text, ok, now, audit, ApiError, oid, limiter
from routes.auth import public_user, new_user, check_credentials
from pymongo import ReturnDocument

bp = Blueprint('settings', __name__, url_prefix='/api')

@bp.get('/settings')
@auth_required()
def settings():
    org = db().organizations.find_one({'_id':g.org_id}) or {}
    return ok({'user':public_user(g.user),'organization':org.get('name'), 'webhook_enabled':bool(org.get('webhook_hash')), 'ai_mode':'OpenAI configured' if current_app.config['OPENAI_API_KEY'] else 'Demo retrieval'})

@bp.put('/settings/profile')
@auth_required()
def profile():
    name=clean_text(body().get('name'),80)
    if len(name)<2: raise ApiError('Name is required',422)
    db().users.update_one({'_id':g.user['_id'],'org_id':g.org_id},{'$set':{'name':name}})
    audit('profile.update','user',g.user['_id'])
    return ok({'ok':True})

@bp.put('/settings/organization')
@auth_required('admin')
def organization():
    name=clean_text(body().get('name'),100)
    if len(name)<2: raise ApiError('Organization name is required',422)
    db().organizations.update_one({'_id':g.org_id},{'$set':{'name':name}})
    audit('organization.update','organization',g.org_id)
    return ok({'ok':True})

@bp.get('/settings/team')
@auth_required('admin')
def team():
    return ok({'items':[public_user(u) for u in db().users.find({'org_id':g.org_id,'active':{'$ne':False}})]})

@bp.post('/settings/team')
@auth_required('admin')
def add_team():
    data=body(); email,password,name,errors=check_credentials(data)
    role=data.get('role')
    if role not in ('engineer','viewer'): errors['role']='Choose engineer or viewer'
    if errors: raise ApiError('Validation failed',422,errors)
    u=new_user(g.org_id,email,password,name,role)
    audit('team.create','user',u['_id'])
    return ok({'user':public_user(u)},201)

@bp.get('/settings/audit')
@auth_required('admin')
def logs():
    return ok({'items':list(db().audit_logs.find({'org_id':g.org_id}).sort('created_at',-1).limit(100))})

@bp.post('/settings/webhook')
@auth_required('admin')
def rotate():
    token=secrets.token_urlsafe(32)
    db().organizations.update_one({'_id':g.org_id},{'$set':{'webhook_hash':hashlib.sha256(token.encode()).hexdigest(),'webhook_actor':g.user['_id']}})
    audit('webhook.rotate','organization',g.org_id)
    return ok({'token':token})

@bp.delete('/settings/webhook')
@auth_required('admin')
def revoke():
    db().organizations.update_one({'_id':g.org_id},{'$unset':{'webhook_hash':'','webhook_actor':''}})
    audit('webhook.revoke','organization',g.org_id)
    return ok({'ok':True})

@bp.post('/integrations/webhook')
@limiter.limit('30 per minute')
def ingest():
    token=request.headers.get('X-IncidentMind-Token','')
    if not token or len(token)>256: raise ApiError('Invalid integration token',401)
    org=db().organizations.find_one({'webhook_hash':hashlib.sha256(token.encode()).hexdigest()})
    if not org: raise ApiError('Invalid integration token',401)
    actor=db().users.find_one({'_id':org.get('webhook_actor'),'org_id':org['_id'],'role':'admin','active':{'$ne':False}})
    if not actor: raise ApiError('Integration disabled',403)
    g.org_id,g.user=org['_id'],actor
    from routes.incidents import create_incident
    # Reuse incident validation and timeline creation; token authorizes only ingestion.
    return create_incident.__wrapped__()
