from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_lesson
from app.services.errors import ApiError

class Favorite(ContractModel):
 lesson_id: str
 path_id: str
 title: str

def favorites(service,credentials):
 with connect(service.database_path) as db:
  owner=require_learning_owner(db,credentials)
  rows=db.execute('''SELECT l.id AS lesson_id,s.path_id,l.title FROM favorite_lessons f JOIN lessons l ON l.id=f.lesson_id
   JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id WHERE p.guest_id=? AND p.lifecycle!='deleted' ORDER BY f.created_at,l.id''',(owner,)).fetchall()
  return [Favorite.model_validate(dict(row)) for row in rows]

def change_favorite(service,credentials,lesson_id,enabled):
 with connect(service.database_path,write=True) as db:
  if owned_lesson(db,require_learning_owner(db,credentials),lesson_id) is None:
   raise ApiError(404,'lesson_not_found','Lesson not found.')
  if enabled: db.execute('INSERT OR IGNORE INTO favorite_lessons(lesson_id) VALUES (?)',(lesson_id,))
  else: db.execute('DELETE FROM favorite_lessons WHERE lesson_id=?',(lesson_id,))
