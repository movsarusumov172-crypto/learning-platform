from pydantic import Field
from app.models import ContractModel
from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.services.learning import require_path
from app.services.errors import ApiError

class TimeEvent(ContractModel):
 request_id: str = Field(min_length=1,max_length=100)
 seconds: int = Field(ge=1,le=3600)

class TimeSummary(ContractModel):
 path_id: str
 total_seconds: int

def total(connection,path_id):
 return connection.execute('SELECT coalesce(sum(seconds),0) FROM learning_time_events WHERE path_id=?',(path_id,)).fetchone()[0]

def get_time(service,credentials,path_id):
 with connect(service.database_path) as connection:
  require_path(connection,require_learning_owner(connection,credentials),path_id)
  return TimeSummary(path_id=path_id,total_seconds=total(connection,path_id))

def add_time(service,credentials,path_id,payload):
 with connect(service.database_path,write=True) as connection:
  require_path(connection,require_learning_owner(connection,credentials),path_id)
  existing=connection.execute('SELECT seconds FROM learning_time_events WHERE path_id=? AND request_id=?',(path_id,payload.request_id)).fetchone()
  if existing and existing['seconds']!=payload.seconds:
   raise ApiError(409,'request_conflict','Request ID was already used with a different duration.')
  if not existing:
   connection.execute('INSERT INTO learning_time_events (path_id,request_id,seconds) VALUES (?,?,?)',(path_id,payload.request_id,payload.seconds))
  return TimeSummary(path_id=path_id,total_seconds=total(connection,path_id))
