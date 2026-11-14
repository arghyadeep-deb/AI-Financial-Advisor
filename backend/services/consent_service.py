from backend.models.models import ConsentRecord, User

def choice(db, owner, purpose):
    """No record means no choice; recorded false remains an explicit denial."""
    row = db.query(ConsentRecord).filter_by(user_id=owner, purpose=purpose).order_by(ConsentRecord.id.desc()).first()
    granted = row.granted if row is not None else None
    return {"state": "never_chosen" if granted is None else "allowed" if granted else "denied",
            "granted": granted}


def allowed(db, owner, purpose):
    user = db.get(User, owner)
    if not user or not user.is_active:
        return False
    row = db.query(ConsentRecord).filter_by(user_id=owner, purpose=purpose).order_by(ConsentRecord.id.desc()).first()
    return bool(row and row.granted)
