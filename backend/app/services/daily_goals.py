"""Daily goals use actual lesson completions or server-confirmed study segments."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from pydantic import Field
from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.services.xp import award, configured_int

class GoalInput(ContractModel):
    type: Literal['lessons','minutes']
    target: int = Field(ge=1,le=1440)

class GoalView(ContractModel):
    type: Literal['lessons','minutes']
    target: int
    progress: float
    percent: float
    completed: bool
    date: str


def current_day(): return datetime.now(timezone.utc).date().isoformat()

def progress(db,owner,kind,day):
    start=int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()); end=start+86400
    if kind=='lessons':
        return db.execute("""SELECT count(*) FROM xp_events
          WHERE owner_id=? AND created_at>=? AND created_at<?
          AND reason IN ('lesson_completed','legacy_lesson')""",(owner,start,end)).fetchone()[0]
    rows=db.execute('''SELECT seg.started_at,seg.ended_at FROM study_segments seg JOIN study_sessions ss ON ss.id=seg.session_id
       WHERE ss.owner_id=? AND seg.started_at<? AND seg.ended_at>?''',(owner,end,start)).fetchall()
    return round(sum(max(0,min(r['ended_at'],end)-max(r['started_at'],start)) for r in rows)/60,2)


def check_goal(db,owner,day):
    row=db.execute('SELECT goal_type,target FROM learning_goals WHERE owner_id=?',(owner,)).fetchone()
    if row and progress(db,owner,row['goal_type'],day)>=row['target']:
        db.execute('INSERT OR IGNORE INTO goal_completions(owner_id,day,goal_type,target) VALUES (?,?,?,?)',(owner,day,row['goal_type'],row['target']))
        award(db,owner,'daily_goal:'+day,'daily_goal',configured_int('LEARNING_XP_DAILY_GOAL',25))


def get_goal(service,credentials):
    with connect(service.database_path) as db:
        owner=require_learning_owner(db,credentials); day=current_day()
        row=db.execute('SELECT goal_type,target FROM learning_goals WHERE owner_id=?',(owner,)).fetchone()
        if row is None: return None
        value=progress(db,owner,row['goal_type'],day)
        return GoalView(type=row['goal_type'],target=row['target'],progress=value,percent=min(100.0,round(value*100/row['target'],2)),completed=value>=row['target'],date=day)


def put_goal(service,credentials,payload):
    with connect(service.database_path,write=True) as db:
        owner=require_learning_owner(db,credentials)
        db.execute('INSERT INTO learning_goals(owner_id,goal_type,target) VALUES (?,?,?) ON CONFLICT(owner_id) DO UPDATE SET goal_type=excluded.goal_type,target=excluded.target',(owner,payload.type,payload.target))
        db.execute('INSERT INTO goal_history(owner_id,goal_type,target) VALUES (?,?,?)',(owner,payload.type,payload.target))
        if payload.type=='lessons' and payload.target<=20:
            db.execute('INSERT INTO learning_profiles(owner_id,daily_goal) VALUES (?,?) ON CONFLICT(owner_id) DO UPDATE SET daily_goal=excluded.daily_goal',(owner,payload.target))
        check_goal(db,owner,current_day())
    return get_goal(service,credentials)


def history(service,credentials):
    with connect(service.database_path) as db:
        owner=require_learning_owner(db,credentials)
        return [dict(row) for row in db.execute('SELECT goal_type,target,created_at FROM goal_history WHERE owner_id=? ORDER BY id DESC',(owner,))]


def calendar(service,credentials):
    with connect(service.database_path) as db:
        owner=require_learning_owner(db,credentials)
        return [dict(row) for row in db.execute('SELECT day,goal_type,target,achieved_at FROM goal_completions WHERE owner_id=? ORDER BY day DESC',(owner,))]
