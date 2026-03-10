from sqlalchemy.orm import Session
from app import models, schemas


def create_stroke_data(db: Session, stroke: schemas.StrokeDataCreate):
    
    stroke_count = len(stroke.coordinates)

    db_stroke = models.StrokeData(
        label=stroke.label,
        status=stroke.status,
        coordinates=stroke.coordinates,
        draw_time=stroke.draw_time,
        stroke_count=stroke_count
    )

    db.add(db_stroke)
    db.commit()
    db.refresh(db_stroke)

    return db_stroke


def get_strokes(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.StrokeData).offset(skip).limit(limit).all()