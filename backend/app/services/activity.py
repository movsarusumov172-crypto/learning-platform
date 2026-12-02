"""Server-owned activity days and restricted IANA timezone changes."""
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import Field, field_validator
from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.services.errors import ApiError

class TimezoneUpdate(ContractModel):
 timezone: str = Field(min_length=1,max_length=100)
 @field_validator('timezone')
 @classmethod
 def valid_timezone(cls,value):
  try: ZoneInfo(value)
  except (ZoneInfoNotFoundError,ValueError): raise ValueError('Unknown IANA timezone') from None
  return value

class Streak(ContractModel):
 timezone: str
 current: int
 best: int
 calendar: list[str]


def timezone_for(db,owner):
 row=db.execute('SELECT timezone FROM user_timezones WHERE owner_id=?',(owner,)).fetchone()
 return ZoneInfo(row['timezone'] if row else 'UTC')

def local_day(db,owner,instant):
 return datetime.fromtimestamp(instant,timezone_for(db,owner)).date().isoformat()

def record_activity(db,owner,source,key,instant):
 db.execute('INSERT OR IGNORE INTO learning_activity_events(owner_id,source,event_key,occurred_at,local_day) VALUES (?,?,?,?,?)',
            (owner,source,str(key),instant,local_day(db,owner,instant)))

def streak_for(db,owner,instant=None):
 now=int(time.time()) if instant is None else instant
 zone=timezone_for(db,owner); today=datetime.fromtimestamp(now,zone).date()
 dates={datetime.fromisoformat(r['local_day']).date() for r in db.execute('SELECT DISTINCT local_day FROM learning_activity_events WHERE owner_id=?',(owner,))}
 d=today if today in dates else today-timedelta(days=1); current=0
 while d in dates: current+=1; d-=timedelta(days=1)
 best=run=0; previous=None
 for d in sorted(dates):
  run=run+1 if previous and d-previous==timedelta(days=1) else 1
  best=max(best,run); previous=d
 return Streak(timezone=zone.key,current=current,best=best,calendar=[d.isoformat() for d in sorted(dates)])

def streak(service,credentials):
 with connect(service.database_path) as db:
  return streak_for(db,require_learning_owner(db,credentials))

def change_timezone(service,credentials,payload):
 instant=int(time.time())
 with connect(service.database_path,write=True) as db:
  owner=require_learning_owner(db,credentials)
  previous=db.execute('SELECT timezone,changed_at FROM user_timezones WHERE owner_id=?',(owner,)).fetchone()
  if previous and previous['timezone']==payload.timezone: return streak_for(db,owner,instant)
  latest=db.execute('SELECT MAX(occurred_at) FROM learning_activity_events WHERE owner_id=?',(owner,)).fetchone()[0]
  if previous and instant-previous['changed_at']<30*86400:
   raise ApiError(409,'timezone_cooldown','Timezone can be changed once every 30 days.')
  if latest is not None and instant-latest<26*3600:
   raise ApiError(409,'timezone_recent_activity','Timezone cannot be changed within 26 hours of recorded activity.')
  db.execute('INSERT INTO user_timezones(owner_id,timezone,changed_at) VALUES (?,?,?) ON CONFLICT(owner_id) DO UPDATE SET timezone=excluded.timezone,changed_at=excluded.changed_at',(owner,payload.timezone,instant))
  return streak_for(db,owner,instant)
