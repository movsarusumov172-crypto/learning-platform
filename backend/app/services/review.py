import json, os
from hashlib import sha256
from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_lesson
from app.models.submission import validate_submission
from app.services.errors import ApiError
from app.services.learning import public_lesson
from app.services.lesson_engine import PrivateAssessment

class ReviewItem(ContractModel):
 lesson_id: str
 block_id: str
 path_id: str
 due_at: int
 stage: int
 block: dict

class ReviewResult(ContractModel):
 lesson_id: str
 block_id: str
 is_correct: bool
 feedback: str
 hint: str | None
 due_at: int
 stage: int
 reviewed_at: int


def intervals():
 try:
  days=tuple(int(value) for value in os.environ.get('LEARNING_REVIEW_INTERVALS_DAYS','1,3,7,14,30').split(','))
  if not days or len(days)>30 or any(d<1 or d>3650 for d in days) or any(a>=b for a,b in zip(days,days[1:])): raise ValueError()
  return days
 except ValueError:
  raise ApiError(503,'review_unavailable','Review configuration is invalid.') from None

def initial_interval(): return intervals()[0]

def due_reviews(service,credentials):
 with connect(service.database_path) as db:
  owner=require_learning_owner(db,credentials)
  rows=db.execute('''SELECT r.lesson_id,r.block_id,s.path_id,r.due_at,r.stage,b.public_json FROM review_items r
   JOIN lesson_blocks b ON b.lesson_id=r.lesson_id AND b.block_id=r.block_id
   JOIN lessons l ON l.id=r.lesson_id JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id
   WHERE p.guest_id=? AND p.lifecycle='active' AND r.due_at < unixepoch(date('now','+1 day')) ORDER BY r.due_at,r.lesson_id,r.block_id''',(owner,)).fetchall()
  return [ReviewItem(lesson_id=r['lesson_id'],block_id=r['block_id'],path_id=r['path_id'],due_at=r['due_at'],stage=r['stage'],block=json.loads(r['public_json'])) for r in rows]

def review_history(service,credentials,limit=None,offset=0):
 with connect(service.database_path) as db:
  owner=require_learning_owner(db,credentials)
  rows=db.execute('''SELECT r.result_json FROM review_attempts r JOIN lessons l ON l.id=r.lesson_id JOIN stages s ON s.id=l.stage_id
   JOIN learning_paths p ON p.id=s.path_id WHERE p.guest_id=? AND p.lifecycle!='deleted' ORDER BY r.id DESC LIMIT ? OFFSET ?''',(owner,limit if limit is not None else -1,offset)).fetchall()
  return [ReviewResult.model_validate_json(row['result_json']) for row in rows]

def submit_review(service,credentials,lesson_id,block_id,request):
 days=intervals(); digest=sha256(request.value.model_dump_json().encode()).hexdigest()
 def check(db):
  if owned_lesson(db,require_learning_owner(db,credentials),lesson_id) is None: raise ApiError(404,'lesson_not_found','Lesson not found.')
  row=db.execute('SELECT answer_hash,result_json FROM review_attempts WHERE lesson_id=? AND block_id=? AND request_id=?',(lesson_id,block_id,request.request_id)).fetchone()
  if row and row['answer_hash']!=digest: raise ApiError(409,'request_conflict','Request ID was already used with a different answer.')
  return ReviewResult.model_validate_json(row['result_json']) if row else None
 with connect(service.database_path) as db:
  previous=check(db)
  if previous: return previous
  item=db.execute('SELECT stage FROM review_items WHERE lesson_id=? AND block_id=?',(lesson_id,block_id)).fetchone()
  if not item: raise ApiError(404,'review_not_found','Review item not found.')
  lesson=owned_lesson(db,require_learning_owner(db,credentials),lesson_id); public=public_lesson(db,lesson,lesson['status'])
  try: submitted=validate_submission(public,{'answers':[{'block_id':block_id,'value':request.value.model_dump()}]})
  except ValueError: raise ApiError(422,'invalid_answers','Answer does not match the exercise.') from None
  block=next(b for b in public.blocks if b.id==block_id)
  private=PrivateAssessment.model_validate_json(db.execute('SELECT private_json FROM assessment_records WHERE lesson_id=? AND block_id=?',(lesson_id,block_id)).fetchone()[0])
  stage=item['stage']
 evaluation=service.engine.evaluate_answer(block,submitted.answers[0].value,private)
 with connect(service.database_path,write=True) as db:
  previous=check(db)
  if previous: return previous
  current=db.execute('SELECT stage FROM review_items WHERE lesson_id=? AND block_id=?',(lesson_id,block_id)).fetchone()
  if current is None or current['stage']!=stage: raise ApiError(409,'review_changed','Review changed. Please retry.')
  next_stage=min(stage+1,len(days)-1) if evaluation.is_correct else 0
  now=db.execute('SELECT unixepoch()').fetchone()[0]
  due=now+days[next_stage]*86400
  result=ReviewResult(lesson_id=lesson_id,block_id=block_id,is_correct=evaluation.is_correct,feedback=evaluation.feedback,hint=evaluation.hint,due_at=due,stage=next_stage,reviewed_at=now)
  db.execute('UPDATE review_items SET stage=?,due_at=? WHERE lesson_id=? AND block_id=?',(next_stage,due,lesson_id,block_id))
  cursor=db.execute('INSERT INTO review_attempts(lesson_id,block_id,request_id,answer_hash,result_json) VALUES (?,?,?,?,?)',(lesson_id,block_id,request.request_id,digest,result.model_dump_json()))
  from app.services.answer_events import record_event
  record_event(db,lesson_id,block_id,'review',cursor.lastrowid,result.is_correct,result.feedback,result.hint,request.value.model_dump_json())
  return result
