from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.deps import get_db
from app.database import Alert
from app.alerts.alert_engine import create_alert, job as run_alert_engine

router = APIRouter()


class CustomAlertRequest(BaseModel):
    symbol: str | None = None
    message: str
    alert_type: str = "price_alert"


@router.get("/")
@router.get("")
def get_alerts(db: Session = Depends(get_db)):
    alerts = (
        db.query(Alert)
        .order_by(Alert.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": a.id,
            "symbol": a.symbol,
            "alert_type": a.alert_type,
            "message": a.message,
            "is_read": a.is_read,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in alerts
    ]


@router.post("/create")
def add_custom_alert(payload: CustomAlertRequest, db: Session = Depends(get_db)):
    msg = payload.message.strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Alert message is required")
    sym = payload.symbol.strip().upper() if payload.symbol else None
    alert = Alert(
        symbol=sym,
        alert_type=payload.alert_type,
        message=msg,
        is_read=False,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return {
        "id": alert.id,
        "symbol": alert.symbol,
        "alert_type": alert.alert_type,
        "message": alert.message,
        "is_read": alert.is_read,
        "created_at": alert.created_at.isoformat() if alert.created_at else None,
    }


@router.post("/scan")
def trigger_scan(db: Session = Depends(get_db)):
    before = db.query(Alert).count()
    run_alert_engine()
    after = db.query(Alert).count()
    return {"status": "ok", "new_alerts": max(0, after - before), "total": after}


@router.get("/unread/count")
def unread_count(db: Session = Depends(get_db)):
    count = db.query(Alert).filter(Alert.is_read == False).count()  # noqa: E712
    return {"count": count}


@router.post("/read/{alert_id}")
def mark_alert_read(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.is_read = True
    db.commit()
    return {"status": "ok", "id": alert_id}


@router.delete("/{alert_id}")
def delete_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    db.delete(alert)
    db.commit()
    return {"status": "deleted", "id": alert_id}


@router.post("/read-all")
def mark_all_read(db: Session = Depends(get_db)):
    db.query(Alert).filter(Alert.is_read == False).update({"is_read": True})  # noqa: E712
    db.commit()
    return {"status": "ok"}


@router.delete("/clear")
def clear_alerts(db: Session = Depends(get_db)):
    db.query(Alert).delete()
    db.commit()
    return {"status": "cleared"}
