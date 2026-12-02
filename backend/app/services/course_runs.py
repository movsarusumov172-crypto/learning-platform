from uuid import uuid4
from pydantic import Field, model_validator
from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import path_lessons
from app.services.learning import require_path, map_path
from app.services.errors import ApiError

class RestartRequest(ContractModel):
 confirm: bool
 request_id: str = Field(min_length=1,max_length=100)
 @model_validator(mode='after')
 def confirmed(self):
  if not self.confirm: raise ValueError('explicit confirmation required')
  return self


def restart(service,credentials,path_id,payload):
 with connect(service.database_path,write=True) as db:
  owner=require_learning_owner(db,credentials)
  path=require_path(db,owner,path_id)
  previous=db.execute('SELECT path_id FROM course_runs WHERE restarted_from=? AND request_id=?',(path_id,payload.request_id)).fetchone()
  if previous:
   old=require_path(db,owner,previous['path_id'])
   return map_path(old,path_lessons(db,old['id']))
  if path['lifecycle']!='active': raise ApiError(409,'path_inactive','Only an active course can be restarted.')
  if path['generation_status'] != 'ready':
   raise ApiError(409, 'course_not_ready', 'Wait for course generation before restarting.')
  rootrow=db.execute('SELECT root_path_id FROM course_runs WHERE path_id=?',(path_id,)).fetchone()
  root=rootrow['root_path_id'] if rootrow else path_id
  new_id=uuid4().hex
  db.execute(
   '''INSERT INTO learning_paths
      (id, guest_id, title, topic, current_level, learning_goal,
       lifecycle, diagnostic_level, lesson_window)
      VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)''',
   (new_id, owner, path['title'], path['topic'], path['current_level'],
    path['learning_goal'], path['diagnostic_level'], path['lesson_window']),
  )
  db.execute('INSERT OR IGNORE INTO course_runs(path_id,root_path_id) VALUES (?,?)',(path_id,root))
  db.execute('INSERT INTO course_runs(path_id,root_path_id,restarted_from,request_id) VALUES (?,?,?,?)',(new_id,root,path_id,payload.request_id))
  first=True
  for stage in db.execute('SELECT * FROM stages WHERE path_id=? ORDER BY position',(path_id,)).fetchall():
   stage_id=uuid4().hex
   db.execute('INSERT INTO stages(id,path_id,position,title) VALUES (?,?,?,?)',(stage_id,new_id,stage['position'],stage['title']))
   for lesson in db.execute('SELECT * FROM lessons WHERE stage_id=? ORDER BY position',(stage['id'],)).fetchall():
    lesson_id=uuid4().hex
    db.execute('INSERT INTO lessons(id,stage_id,position,title,objective) VALUES (?,?,?,?,?)',(lesson_id,stage_id,lesson['position'],lesson['title'],lesson['objective']))
    row=db.execute('SELECT root_lesson_id FROM lesson_lineage WHERE lesson_id=?',(lesson['id'],)).fetchone(); root_lesson=row['root_lesson_id'] if row else lesson['id']
    db.execute('INSERT OR IGNORE INTO lesson_lineage(lesson_id,root_lesson_id) VALUES (?,?)',(lesson['id'],root_lesson))
    db.execute('INSERT INTO lesson_lineage(lesson_id,root_lesson_id) VALUES (?,?)',(lesson_id,root_lesson))
    db.execute('INSERT INTO lesson_progress(lesson_id,status) VALUES (?,?)',(lesson_id,'available' if first else 'locked')); first=False
    db.execute('''INSERT INTO lesson_blocks(lesson_id,block_id,position,public_json)
      SELECT ?,block_id,position,public_json FROM lesson_blocks WHERE lesson_id=?''',(lesson_id,lesson['id']))
    db.execute('''INSERT INTO assessment_records(lesson_id,block_id,private_json)
      SELECT ?,block_id,private_json FROM assessment_records WHERE lesson_id=?''',(lesson_id,lesson['id']))
    db.execute(
     '''INSERT INTO exercise_workspaces(lesson_id, block_id, config_json)
        SELECT ?, block_id, config_json FROM exercise_workspaces WHERE lesson_id = ?''',
     (lesson_id, lesson['id']),
    )
  db.execute("UPDATE learning_paths SET lifecycle='archived' WHERE id=?",(path_id,))
  db.execute("UPDATE study_sessions SET status='finished',ended_at=last_seen_at WHERE path_id=? AND status IN ('running','paused')",(path_id,))
  return map_path(require_path(db,owner,new_id),path_lessons(db,new_id))


def runs(service,credentials,path_id):
 with connect(service.database_path) as db:
  owner=require_learning_owner(db,credentials); require_path(db,owner,path_id)
  row=db.execute('SELECT root_path_id FROM course_runs WHERE path_id=?',(path_id,)).fetchone(); root=row['root_path_id'] if row else path_id
  paths=db.execute('''SELECT p.* FROM learning_paths p LEFT JOIN course_runs r ON r.path_id=p.id
    WHERE p.guest_id=? AND p.lifecycle!='deleted' AND (r.root_path_id=? OR p.id=?) ORDER BY p.rowid''',(owner,root,root)).fetchall()
  return [map_path(path,path_lessons(db,path['id'])) for path in paths]
