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
  legacy=total(connection,path_id)
 from app.services.study_sessions import stats
 confirmed=stats(service,credentials,path_id).confirmed_total_seconds
 return TimeSummary(path_id=path_id,total_seconds=legacy+confirmed)

