from datetime import date
from typing import Literal

from pydantic import Field, field_validator

from app.database.connection import connect
from app.database.identity import require_learning_owner
from app.database.learning_store import owned_path
from app.models import ContractModel
from app.services.errors import ApiError


class Preferences(ContractModel):
    pace: Literal['slow', 'normal', 'fast']
    minutes_per_day: int = Field(ge=1, le=1440)
    target_date: date | None = None

    @field_validator('target_date', mode='before')
    @classmethod
    def parse_date(cls, value):
        if isinstance(value, str):
            return date.fromisoformat(value)
        return value


def get_preferences(service, credentials, path_id):
    with connect(service.database_path) as db:
        path = owned_path(db, require_learning_owner(db, credentials), path_id)
        if path is None:
            raise ApiError(404, 'path_not_found', 'Learning path not found.')
        preferences = db.execute('SELECT pace,minutes_per_day,target_date,updated_at FROM adaptive_preferences WHERE path_id=?', (path_id,)).fetchone()
        return {'path_id': path_id, 'initial_level': path['current_level'], 'learning_goal': path['learning_goal'],
                'preferences': dict(preferences) if preferences else None}


def put_preferences(service, credentials, path_id, preferences):
    with connect(service.database_path, write=True) as db:
        path = owned_path(db, require_learning_owner(db, credentials), path_id)
        if path is None:
            raise ApiError(404, 'path_not_found', 'Learning path not found.')
        target = preferences.target_date.isoformat() if preferences.target_date else None
        current = db.execute('SELECT pace,minutes_per_day,target_date FROM adaptive_preferences WHERE path_id=?', (path_id,)).fetchone()
        values = (preferences.pace, preferences.minutes_per_day, target)
        if current is None or tuple(current) != values:
            db.execute('''INSERT INTO adaptive_preferences(path_id,pace,minutes_per_day,target_date)
                VALUES(?,?,?,?) ON CONFLICT(path_id) DO UPDATE SET pace=excluded.pace,
                minutes_per_day=excluded.minutes_per_day,target_date=excluded.target_date,updated_at=unixepoch()''', (path_id, *values))
            db.execute('INSERT INTO adaptive_preference_history(path_id,pace,minutes_per_day,target_date) VALUES(?,?,?,?)', (path_id, *values))
    return get_preferences(service, credentials, path_id)
