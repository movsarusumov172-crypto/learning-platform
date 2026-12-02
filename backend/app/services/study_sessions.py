"""Server-timed sessions. Only intervals followed by timely activity are credited."""
import os
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from pydantic import Field

from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_path
from app.models import ContractModel
from app.services.errors import ApiError

class SessionStart(ContractModel):
    request_id: str = Field(min_length=1, max_length=100)

class SessionView(ContractModel):
    id: str
    path_id: str
    status: str
    started_at: int
    last_seen_at: int
    ended_at: int | None
    heartbeat_seconds: int
    idle_seconds: int

class TimeStatistics(ContractModel):
    confirmed_today_seconds: int
    confirmed_week_seconds: int
    confirmed_month_seconds: int
    confirmed_total_seconds: int
    legacy_seconds: int
    finished_sessions: int
    average_session_seconds: float | None


def settings():
    try:
        heartbeat=int(os.environ.get('LEARNING_HEARTBEAT_SECONDS','30'))
        idle=int(os.environ.get('LEARNING_IDLE_TIMEOUT_SECONDS','90'))
        if not (1 <= heartbeat <= idle <= 3600): raise ValueError()
        return heartbeat,idle
    except ValueError:
        raise ApiError(503,'time_unavailable','Learning time configuration is invalid.') from None


def now(): return int(time.time())

def view(row):
    heartbeat,idle=settings()
    return SessionView(id=row['id'],path_id=row['path_id'],status=row['status'],started_at=row['started_at'],last_seen_at=row['last_seen_at'],ended_at=row['ended_at'],heartbeat_seconds=heartbeat,idle_seconds=idle)


def expire(db, owner, instant, idle):
    db.execute("UPDATE study_sessions SET status='finished',ended_at=last_seen_at WHERE owner_id=? AND status='running' AND ?-last_seen_at>?",(owner,instant,idle))


def require_session(db,owner,session_id):
    row=db.execute('''SELECT ss.* FROM study_sessions ss JOIN learning_paths p ON p.id=ss.path_id
                      WHERE ss.id=? AND ss.owner_id=? AND p.guest_id=? AND p.lifecycle!='deleted' ''',(session_id,owner,owner)).fetchone()
    if row is None: raise ApiError(404,'study_session_not_found','Learning session not found.')
    return row


def start(service,credentials,path_id,payload):
    _,idle=settings(); instant=now()
    with connect(service.database_path,write=True) as db:
        owner=require_learning_owner(db,credentials)
        path=owned_path(db,owner,path_id)
        if path is None: raise ApiError(404,'path_not_found','Learning path not found.')
        if path['lifecycle']!='active': raise ApiError(409,'path_inactive','Learning path is not active.')
        expire(db,owner,instant,idle)
        old=db.execute('SELECT * FROM study_sessions WHERE path_id=? AND request_id=?',(path_id,payload.request_id)).fetchone()
        if old is not None: return view(old)
        if db.execute("SELECT 1 FROM study_sessions WHERE owner_id=? AND status='running'",(owner,)).fetchone():
            raise ApiError(409,'study_session_active','A learning session is already active.')
        session_id=uuid4().hex
        db.execute("INSERT INTO study_sessions(id,owner_id,path_id,request_id,status,started_at,last_seen_at) VALUES (?,?,?,?,'running',?,?)",(session_id,owner,path_id,payload.request_id,instant,instant))
        return view(require_session(db,owner,session_id))


def update(service,credentials,session_id,action):
    _,idle=settings(); instant=now()
    with connect(service.database_path,write=True) as db:
        owner=require_learning_owner(db,credentials)
        expire(db,owner,instant,idle)
        row=require_session(db,owner,session_id)
        if row['status']=='finished':
            if action in {'finish','heartbeat'}: return view(row)
            raise ApiError(409,'study_session_finished','Learning session is finished.')
        if action=='resume':
            if row['status']=='running': return view(row)
            if db.execute("SELECT 1 FROM study_sessions WHERE owner_id=? AND status='running'",(owner,)).fetchone():
                raise ApiError(409,'study_session_active','A learning session is already active.')
            db.execute("UPDATE study_sessions SET status='running',last_seen_at=? WHERE id=?",(instant,session_id))
        else:
            if row['status']=='running':
                end=max(row['last_seen_at'],instant)
                if end>row['last_seen_at']:
                    db.execute('INSERT INTO study_segments(session_id,started_at,ended_at) VALUES (?,?,?)',(session_id,row['last_seen_at'],end))
                    from app.services.daily_goals import check_goal
                    first=datetime.fromtimestamp(row['last_seen_at'],timezone.utc).date()
                    last=datetime.fromtimestamp(end,timezone.utc).date()
                    while first<=last:
                        check_goal(db,owner,first.isoformat())
                        first+=timedelta(days=1)
                db.execute('UPDATE study_sessions SET last_seen_at=? WHERE id=?',(end,session_id))
            if action=='pause': db.execute("UPDATE study_sessions SET status='paused' WHERE id=?",(session_id,))
            elif action=='finish': db.execute("UPDATE study_sessions SET status='finished',ended_at=? WHERE id=?",(instant,session_id))
            elif action=='heartbeat' and row['status']!='running': raise ApiError(409,'study_session_paused','Learning session is paused.')
        return view(require_session(db,owner,session_id))


def stats(service,credentials,path_id=None):
    instant=now(); today=datetime.fromtimestamp(instant,timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0)
    day=int(today.timestamp()); week=int((today-timedelta(days=today.weekday())).timestamp()); month=int(today.replace(day=1).timestamp())
    with connect(service.database_path) as db:
        owner=require_learning_owner(db,credentials)
        if path_id is not None and owned_path(db,owner,path_id) is None: raise ApiError(404,'path_not_found','Learning path not found.')
        rows=db.execute('''SELECT seg.started_at,seg.ended_at FROM study_segments seg JOIN study_sessions ss ON ss.id=seg.session_id
          JOIN learning_paths p ON p.id=ss.path_id WHERE p.guest_id=? AND p.lifecycle!='deleted' AND (? IS NULL OR p.id=?)''',(owner,path_id,path_id)).fetchall()
        def since(start): return sum(max(0,min(r['ended_at'],instant)-max(r['started_at'],start)) for r in rows)
        total=sum(r['ended_at']-r['started_at'] for r in rows)
        legacy=db.execute('''SELECT coalesce(sum(t.seconds),0) FROM learning_time_events t JOIN learning_paths p ON p.id=t.path_id
           WHERE p.guest_id=? AND p.lifecycle!='deleted' AND (? IS NULL OR p.id=?)''',(owner,path_id,path_id)).fetchone()[0]
        finished=db.execute('''SELECT count(*) FROM study_sessions ss JOIN learning_paths p ON p.id=ss.path_id
           WHERE p.guest_id=? AND p.lifecycle!='deleted' AND ss.status='finished' AND (? IS NULL OR p.id=?)''',(owner,path_id,path_id)).fetchone()[0]
        finished_total=db.execute('''SELECT coalesce(sum(seg.ended_at-seg.started_at),0) FROM study_segments seg JOIN study_sessions ss ON ss.id=seg.session_id
           JOIN learning_paths p ON p.id=ss.path_id WHERE p.guest_id=? AND p.lifecycle!='deleted' AND ss.status='finished' AND (? IS NULL OR p.id=?)''',(owner,path_id,path_id)).fetchone()[0]
        return TimeStatistics(confirmed_today_seconds=since(day),confirmed_week_seconds=since(week),confirmed_month_seconds=since(month),confirmed_total_seconds=total,legacy_seconds=legacy,finished_sessions=finished,average_session_seconds=round(finished_total/finished,2) if finished else None)
