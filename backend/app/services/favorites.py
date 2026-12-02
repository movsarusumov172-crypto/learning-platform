import json
from typing import Literal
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


class FavoriteItem(ContractModel):
 type: Literal["lesson", "exercise"]
 path_id: str
 lesson_id: str
 title: str
 block_id: str | None = None
 block: dict | None = None
 created_at: int


def favorite_items(service, credentials, item_type=None, path_id=None):
 with connect(service.database_path) as db:
  owner = require_learning_owner(db, credentials)
  params = (owner, path_id, path_id)
  lessons = db.execute("""SELECT s.path_id,l.id AS lesson_id,l.title,f.created_at FROM favorite_lessons f
   JOIN lessons l ON l.id=f.lesson_id JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id
   WHERE p.guest_id=? AND p.lifecycle!='deleted' AND (? IS NULL OR p.id=?)""", params).fetchall()
  blocks = db.execute("""SELECT s.path_id,l.id AS lesson_id,l.title,f.block_id,f.created_at,b.public_json FROM favorite_blocks f
   JOIN lesson_blocks b ON b.lesson_id=f.lesson_id AND b.block_id=f.block_id
   JOIN lessons l ON l.id=f.lesson_id JOIN stages s ON s.id=l.stage_id JOIN learning_paths p ON p.id=s.path_id
   WHERE p.guest_id=? AND p.lifecycle!='deleted' AND (? IS NULL OR p.id=?)""", params).fetchall()
  result=[]
  if item_type in (None, 'lesson'):
   result.extend(FavoriteItem(type='lesson',path_id=r['path_id'],lesson_id=r['lesson_id'],title=r['title'],created_at=r['created_at']) for r in lessons)
  if item_type in (None, 'exercise'):
   result.extend(FavoriteItem(type='exercise',path_id=r['path_id'],lesson_id=r['lesson_id'],title=r['title'],block_id=r['block_id'],block=json.loads(r['public_json']),created_at=r['created_at']) for r in blocks)
  return sorted(result,key=lambda r:(-r.created_at,r.lesson_id,r.block_id or ''))


def change_favorite_block(service,credentials,lesson_id,block_id,enabled):
 with connect(service.database_path,write=True) as db:
  if owned_lesson(db,require_learning_owner(db,credentials),lesson_id) is None:
   raise ApiError(404,'lesson_not_found','Lesson not found.')
  row=db.execute('SELECT public_json FROM lesson_blocks WHERE lesson_id=? AND block_id=?',(lesson_id,block_id)).fetchone()
  if row is None or json.loads(row['public_json'])['type'] not in {'multiple_choice','text_input','practice'}:
   raise ApiError(404,'exercise_not_found','Exercise not found.')
  if enabled: db.execute('INSERT OR IGNORE INTO favorite_blocks(lesson_id,block_id) VALUES (?,?)',(lesson_id,block_id))
  else: db.execute('DELETE FROM favorite_blocks WHERE lesson_id=? AND block_id=?',(lesson_id,block_id))
