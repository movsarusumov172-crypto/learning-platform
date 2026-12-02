"""Interface choices stored on the server so they follow the learner across devices."""

from pydantic import Field, field_validator

from app.database.connection import connect
from app.database.identity import Credentials, require_learning_owner
from app.models import ContractModel


class InterfacePreferences(ContractModel):
    # Shown for guests; an account shows its own name, changed through PATCH /auth/me.
    display_name: str | None = Field(default=None, max_length=80)
    show_mentor: bool = True
    reduce_motion: bool = False

    @field_validator("display_name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


def get_preferences(service, credentials: Credentials) -> InterfacePreferences:
    with connect(service.database_path) as connection:
        owner = require_learning_owner(connection, credentials)
        row = connection.execute(
            "SELECT display_name, show_mentor, reduce_motion FROM interface_preferences "
            "WHERE owner_id = ?", (owner,),
        ).fetchone()
    if row is None:
        return InterfacePreferences()
    return InterfacePreferences(
        display_name=row["display_name"],
        show_mentor=bool(row["show_mentor"]),
        reduce_motion=bool(row["reduce_motion"]),
    )


def put_preferences(
    service, credentials: Credentials, preferences: InterfacePreferences,
) -> InterfacePreferences:
    with connect(service.database_path, write=True) as connection:
        owner = require_learning_owner(connection, credentials)
        connection.execute(
            """
            INSERT INTO interface_preferences (owner_id, display_name, show_mentor, reduce_motion)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (owner_id) DO UPDATE SET
                display_name = excluded.display_name,
                show_mentor = excluded.show_mentor,
                reduce_motion = excluded.reduce_motion
            """,
            (owner, preferences.display_name, int(preferences.show_mentor),
             int(preferences.reduce_motion)),
        )
    return preferences
