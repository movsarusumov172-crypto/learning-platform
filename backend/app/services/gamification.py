import json
from datetime import datetime, timezone, timedelta
from pydantic import Field
from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.services.xp import level_info

class GoalUpdate(ContractModel):
 lessons_per_day: int = Field(ge=1,le=20)

class Achievement(ContractModel):
 id: str
 title: str

class Gamification(ContractModel):
 xp: int
 level: int
 xp_in_level: int
 xp_to_next_level: int
 level_progress_percent: float
 current_streak: int
 best_streak: int
 daily_goal: int | None
 daily_completed: int
 daily_goal_percent: float | None
 achievements: list[Achievement]


def gamification(service,credentials):
 with connect(service.database_path) as connection:
  owner=require_learning_owner(connection,credentials)
  goal=connection.execute('SELECT daily_goal FROM learning_profiles WHERE owner_id=?',(owner,)).fetchone()
  rows=connection.execute('''SELECT a.lesson_id,a.created_at,a.result_json FROM attempts a
   JOIN lessons l ON l.id=a.lesson_id JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id
   WHERE p.guest_id=? AND p.lifecycle!='deleted' ORDER BY a.created_at,a.id''',(owner,)).fetchall()
  completed={}
  for row in rows:
   if json.loads(row['result_json'])['status']=='completed':
    completed.setdefault(row['lesson_id'], datetime.fromtimestamp(row['created_at'],timezone.utc).date())
  today=datetime.now(timezone.utc).date()
  dates=set(completed.values())
  current=0; d=today if today in dates else today-timedelta(days=1)
  while d in dates:
   current+=1; d-=timedelta(days=1)
  best=run=0; previous=None
  for d in sorted(dates):
   run=run+1 if previous and d-previous==timedelta(days=1) else 1
   best=max(best,run); previous=d
  xp=connection.execute("SELECT coalesce(sum(amount),0) FROM xp_events WHERE owner_id=?",(owner,)).fetchone()[0]
  level,rem,to_next,percent=level_info(xp)
  achievements=[]
  if len(completed)>=1: achievements.append(Achievement(id='first_lesson',title='Первый урок'))
  if len(completed)>=5: achievements.append(Achievement(id='five_lessons',title='Пять уроков'))
  return Gamification(xp=xp,level=level,xp_in_level=rem,xp_to_next_level=to_next,level_progress_percent=percent,current_streak=current,best_streak=best,daily_goal=goal['daily_goal'] if goal else None,daily_completed=sum(d==today for d in completed.values()),daily_goal_percent=min(100.0,round(100*sum(d==today for d in completed.values())/goal['daily_goal'],2)) if goal else None,achievements=achievements)

def set_goal(service,credentials,payload):
 from app.services.daily_goals import GoalInput, put_goal
 put_goal(service,credentials,GoalInput(type='lessons',target=payload.lessons_per_day))
 return gamification(service,credentials)
