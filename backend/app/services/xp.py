"""Transactional, idempotent learning rewards and XP level calculations."""
import os
from app.services.errors import ApiError


def configured_int(name, default, minimum=0):
    try:
        value=int(os.environ.get(name,str(default)))
        if value < minimum or value > 100000: raise ValueError()
        return value
    except ValueError:
        raise ApiError(503,'rewards_unavailable','Reward configuration is invalid.') from None


def level_info(xp):
    base=configured_int('LEARNING_LEVEL_BASE_XP',100,1)
    step=configured_int('LEARNING_LEVEL_STEP_XP',50,0)
    level=1
    while xp >= base+(level-1)*step:
        xp-=base+(level-1)*step
        level+=1
    required=base+(level-1)*step
    return level,xp,required-xp,round(xp*100/required,2)


def award(db,owner,event_key,reason,amount):
    before=db.execute('SELECT coalesce(sum(amount),0) FROM xp_events WHERE owner_id=?',(owner,)).fetchone()[0]
    cursor=db.execute('INSERT OR IGNORE INTO xp_events(owner_id,event_key,reason,amount,created_at) VALUES (?,?,?,?,unixepoch())',(owner,event_key,reason,amount))
    if not cursor.rowcount: return False
    old_level=level_info(before)[0]; new_level=level_info(before+amount)[0]
    db.executemany('INSERT OR IGNORE INTO level_history(owner_id,level,achieved_at) VALUES (?,?,unixepoch())',[(owner,level) for level in range(old_level+1,new_level+1)])
    return True


def history(service, credentials):
    from app.database.connection import connect
    from app.database.identity import require_learning_owner
    with connect(service.database_path) as db:
        owner = require_learning_owner(db, credentials)
        return [dict(row) for row in db.execute(
            "SELECT event_key,reason,amount,created_at FROM xp_events WHERE owner_id=? ORDER BY id DESC", (owner,)
        )]


def levels(service, credentials):
    from app.database.connection import connect
    from app.database.identity import require_learning_owner
    with connect(service.database_path) as db:
        owner = require_learning_owner(db, credentials)
        return [dict(row) for row in db.execute(
            "SELECT level,achieved_at FROM level_history WHERE owner_id=? ORDER BY level", (owner,)
        )]
