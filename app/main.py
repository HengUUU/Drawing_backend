from fastapi import FastAPI, Depends
from typing import List
from app.database import engine, get_db
from sqlalchemy import text
from app import crud, schemas
from sqlalchemy.orm import Session

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Stroke dataset API running"}


@app.get("/test-db")
def test_db():
    try:
        with engine.connect() as connection:
            connection.execute(text("select 1"))
            return {"status": "Database connected"}
    except Exception as e:
        return {"error":str(e)}
    
    
@app.post("/stroke-data", response_model=schemas.StrokeDataResponse)
def create_stroke(stroke: schemas.StrokeDataCreate, db: Session = Depends(get_db)):
    return crud.create_stroke_data(db=db, stroke=stroke)


@app.get("/stroke-data", response_model=List[schemas.StrokeDataResponse])
def read_strokes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_strokes(db, skip=skip, limit=limit)

@app.get("/drawing-task", response_model=DrawingTask)
def get_drawing_task():

    label = random.choice(NUMBERS)
    status = random.choice(STATUS_TYPES)

    image_map = {
        0: "clean",
        1: "overlap",
        2: "strong_overlap"
    }

    return {
        "label": label,
        "status": status,
        "image_url": f"/images/{image_map[status]}.png"
    }