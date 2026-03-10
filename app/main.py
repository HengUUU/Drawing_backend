from fastapi import FastAPI, Depends, HTTPException
from typing import List
from app.database import engine, get_db
from sqlalchemy import text
from app import crud, schemas, models
from sqlalchemy.orm import Session
import random

app = FastAPI(title="Stroke Dataset Collection API", version="1.0.0")

# Create tables on startup
@app.on_event("startup")
async def startup_event():
    try:
        models.Base.metadata.create_all(bind=engine)
    except Exception as e:
        print(f"Warning: Could not create tables at startup: {e}")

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
    """Submit a completed drawing.
    
    Body parameters:
    - label: Number drawn (100-999)
    - status: Condition (0=clean, 1=slight_overlap, 2=strong_overlap)
    - coordinates: Array of points [[x1,y1], [x2,y2], ...]
    - draw_time: Time in seconds (optional)
    
    Returns 404 if task doesn't exist.
    Returns 409 if task already completed.
    Automatically marks task as completed on success.
    """
    try:
        # Verify task exists
        task = db.query(models.DrawingTask).filter(
            models.DrawingTask.label == stroke.label,
            models.DrawingTask.status == stroke.status
        ).first()
        
        if not task:
            raise HTTPException(status_code=404, detail=f"Task not found for label={stroke.label}, status={stroke.status}")
        
        if task.completed:
            raise HTTPException(status_code=409, detail=f"Task already completed for label={stroke.label}, status={stroke.status}")
        
        # Save stroke data
        db_stroke = crud.create_stroke_data(db=db, stroke=stroke)
        
        # Mark task as completed
        task.completed = True
        db.commit()
        
        return db_stroke
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error saving stroke: {str(e)}")


@app.get("/stroke-data", response_model=List[schemas.StrokeDataResponse])
def read_strokes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_strokes(db, skip=skip, limit=limit)

@app.get("/drawing-task", response_model=dict)
def get_drawing_task(db: Session = Depends(get_db)):
    """Get the next incomplete drawing task.
    
    Returns:
    - label: The number to draw (100-999)
    - status: Writing condition (0=clean, 1=slight_overlap, 2=strong_overlap)
    - image_url: Reference image showing the condition
    
    Returns 404 when all 3000 tasks are completed.
    """
    task = db.query(models.DrawingTask).filter(models.DrawingTask.completed == False).first()
    if not task:
        raise HTTPException(status_code=404, detail="All 3000 tasks have been completed!")
    
    image_map = {
        0: "clean",
        1: "slight_overlap",
        2: "strong_overlap"
    }
    return {
        "label": task.label,
        "status": task.status,
        "image_url": f"/images/{image_map[task.status]}.png"
    }

@app.post("/init-tasks", response_model=dict)
def init_tasks(db: Session = Depends(get_db)):
    """Initialize all 3000 drawing tasks.
    
    Creates 1000 random numbers (10-1009: 2 and 3-digit) × 3 conditions:
    - 0: Clean (digits separated)
    - 1: Slight Overlap (digits touch slightly)
    - 2: Strong Overlap (digits overlap significantly)
    
    Returns 409 error if tasks already exist.
    """
    try:
        existing_count = db.query(models.DrawingTask).count()
        if existing_count > 0:
            raise HTTPException(status_code=409, detail=f"Tasks already initialized ({existing_count} exist)")
        
        numbers = random.sample(range(10, 1010), 1000)
        for num in numbers:
            for status in [0, 1, 2]:
                task = models.DrawingTask(label=num, status=status, completed=False)
                db.add(task)
        db.commit()
        return {"message": "3000 tasks initialized successfully", "total_tasks": 3000}
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in init_tasks: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error initializing tasks: {str(e)}")