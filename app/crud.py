from sqlalchemy.orm import Session
from app import models, schemas


def create_stroke_data(db: Session, label: int, status: int, coordinates: list, draw_time: float, stroke_count: int, image_path: str):
    
    db_stroke = models.StrokeData(
        label=label,
        status=status,
        coordinates=coordinates,
        draw_time=draw_time,
        stroke_count=stroke_count,
        image_path=image_path
    )

    db.add(db_stroke)
    db.commit()
    db.refresh(db_stroke)

    return db_stroke


def get_strokes(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.StrokeData).offset(skip).limit(limit).all()