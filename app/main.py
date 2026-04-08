from fastapi import FastAPI, Depends, HTTPException, Form, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from typing import List
from app.database import engine, get_db
from sqlalchemy import text
from app import crud, schemas, models
from sqlalchemy.orm import Session
import random
import csv
import json
import io
import os
import shutil
import uuid
from datetime import datetime

app = FastAPI(title="Stroke Dataset Collection API", version="1.0.0")

# Mount static files
os.makedirs("app/uploads/drawings", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="app/uploads"), name="uploads")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (for development)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
def create_stroke(
    label: int = Form(...),
    status: int = Form(...),
    coordinates_str: str = Form(...),
    draw_time: float = Form(0.0),
    stroke_count: int = Form(0),
    image: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Submit a completed drawing."""
    try:
        # Verify task exists
        task = db.query(models.DrawingTask).filter(
            models.DrawingTask.label == label,
            models.DrawingTask.status == status
        ).first()
        
        if not task:
            raise HTTPException(status_code=404, detail=f"Task not found for label={label}, status={status}")
        
        if task.completed:
            raise HTTPException(status_code=409, detail=f"Task already completed for label={label}, status={status}")
        
        # parse coords
        coordinates = json.loads(coordinates_str)
        
        # Save image
        upload_dir = "app/uploads/drawings"
        os.makedirs(upload_dir, exist_ok=True)
        file_extension = image.filename.split('.')[-1] if image.filename and '.' in image.filename else 'png'
        filename = f"{uuid.uuid4()}.{file_extension}"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(image.file, buffer)
            
        relative_path = f"/uploads/drawings/{filename}"
        
        # Save stroke data
        db_stroke = crud.create_stroke_data(
            db=db, 
            label=label, 
            status=status, 
            coordinates=coordinates, 
            draw_time=draw_time, 
            stroke_count=stroke_count, 
            image_path=relative_path
        )
        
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
    task = db.query(models.DrawingTask).filter(
        models.DrawingTask.completed == False
    ).order_by(models.DrawingTask.id.asc()).first()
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
def init_tasks(db: Session = Depends(get_db), force: bool = False):
    """Initialize all 3000 drawing tasks.
    
    Creates 1000 random numbers (10-1009: 2 and 3-digit) × 3 conditions:
    - 0: Clean (digits separated)
    - 1: Slight Overlap (digits touch slightly)
    - 2: Strong Overlap (digits overlap significantly)
    
    Parameters:
    - force: If True, reset all data and reinitialize (CAUTION: Deletes all drawings)
    
    Returns 409 error if tasks already exist (unless force=True).
    """
    try:
        existing_count = db.query(models.DrawingTask).count()
        
        # If force=True, clear everything
        if force:
            db.query(models.StrokeData).delete()
            db.query(models.DrawingTask).delete()
            db.commit()
            existing_count = 0
            if os.path.exists("app/uploads/drawings"):
                shutil.rmtree("app/uploads/drawings")
        
        if existing_count > 0:
            raise HTTPException(
                status_code=409, 
                detail=f"Tasks already initialized ({existing_count} exist). Use ?force=true to reset and reinitialize."
            )
        
        numbers = random.sample(range(10, 1010), 1000)
        for num in numbers:
            for status in [0, 1, 2]:
                task = models.DrawingTask(label=num, status=status, completed=False)
                db.add(task)
        db.commit()
        return {
            "message": "3000 tasks initialized successfully",
            "total_tasks": 3000,
            "success": True
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in init_tasks: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error initializing tasks: {str(e)}")


@app.post("/reset-database")
def reset_database(db: Session = Depends(get_db), confirm: bool = False):
    """
    Completely reset the database - deletes all drawings AND tasks.
    
    USE WITH CAUTION! This action cannot be undone.
    
    Parameters:
    - confirm: Must be True to actually execute the reset
    
    Returns info about what was deleted.
    """
    try:
        if not confirm:
            total_drawings = db.query(models.StrokeData).count()
            total_tasks = db.query(models.DrawingTask).count()
            return {
                "status": "not_confirmed",
                "message": "Use confirm=true to actually reset",
                "will_delete_drawings": total_drawings,
                "will_delete_tasks": total_tasks
            }
        
        # Delete all data
        drawings_deleted = db.query(models.StrokeData).delete()
        tasks_deleted = db.query(models.DrawingTask).delete()
        db.commit()
        
        if os.path.exists("app/uploads/drawings"):
            shutil.rmtree("app/uploads/drawings")
        
        return {
            "status": "success",
            "message": "Database reset complete",
            "drawings_deleted": drawings_deleted,
            "tasks_deleted": tasks_deleted
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error resetting database: {str(e)}")


@app.get("/stats", response_model=dict)
def get_stats(db: Session = Depends(get_db)):
    """Get dataset collection statistics.
    
    Returns:
    - total_tasks: Total number of tasks (3000 if initialized)
    - completed_tasks: Number of completed tasks
    - remaining_tasks: Number of incomplete tasks
    - collected_drawings: Number of drawings collected
    - is_initialized: Whether tasks have been initialized
    """
    try:
        total_tasks = db.query(models.DrawingTask).count()
        completed_tasks = db.query(models.DrawingTask).filter(models.DrawingTask.completed == True).count()
        remaining_tasks = total_tasks - completed_tasks
        collected_drawings = db.query(models.StrokeData).count()
        
        return {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "remaining_tasks": remaining_tasks,
            "collected_drawings": collected_drawings,
            "is_initialized": total_tasks > 0,
            "progress_percentage": round((completed_tasks / total_tasks * 100) if total_tasks > 0 else 0, 2)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching stats: {str(e)}")


@app.get("/collected-data", response_model=dict)
def get_collected_data(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    """Get collected drawing data with pagination.
    
    Returns:
    - data: Array of collected drawings
    - total: Total number of drawings in database
    - skip: Number of records skipped
    - limit: Number of records returned
    """
    try:
        total = db.query(models.StrokeData).count()
        drawings = db.query(models.StrokeData).offset(skip).limit(limit).all()
        
        data = []
        for drawing in drawings:
            data.append({
                "id": drawing.id,
                "label": drawing.label,
                "status": drawing.status,
                "status_name": ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
                "coordinates_count": len(drawing.coordinates) if drawing.coordinates else 0,
                "draw_time": drawing.draw_time,
                "stroke_count": drawing.stroke_count,
                "image_path": drawing.image_path,
                "created_at": drawing.created_at.isoformat() if drawing.created_at else None
            })
        
        return {
            "data": data,
            "total": total,
            "skip": skip,
            "limit": limit
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")


@app.get("/collected-data/{drawing_id}", response_model=dict)
def get_drawing_detail(drawing_id: int, db: Session = Depends(get_db)):
    """Get detailed information about a specific drawing.
    
    Returns all data including full coordinate array.
    """
    try:
        drawing = db.query(models.StrokeData).filter(models.StrokeData.id == drawing_id).first()
        
        if not drawing:
            raise HTTPException(status_code=404, detail=f"Drawing with id {drawing_id} not found")
        
        return {
            "id": drawing.id,
            "label": drawing.label,
            "status": drawing.status,
            "status_name": ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
            "coordinates": drawing.coordinates,
            "coordinates_count": len(drawing.coordinates) if drawing.coordinates else 0,
            "draw_time": drawing.draw_time,
            "stroke_count": drawing.stroke_count,
            "image_path": drawing.image_path,
            "created_at": drawing.created_at.isoformat() if drawing.created_at else None
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching drawing: {str(e)}")


@app.delete("/delete-drawing/{drawing_id}")
def delete_drawing(drawing_id: int, db: Session = Depends(get_db)):
    """
    Delete a drawing by ID from the stroke_data table.
    """
    try:
        drawing = db.query(models.StrokeData).filter(models.StrokeData.id == drawing_id).first()
        
        if not drawing:
            raise HTTPException(status_code=404, detail=f"Drawing with id {drawing_id} not found")
        
        # Mark corresponding task as incomplete so the stats update correctly
        task = db.query(models.DrawingTask).filter(
            models.DrawingTask.label == drawing.label,
            models.DrawingTask.status == drawing.status
        ).first()
        
        if task:
            task.completed = False
        
        # Delete the drawing
        image_path = drawing.image_path
        db.delete(drawing)
        db.commit()
        
        if image_path:
            full_path = os.path.join("app", image_path.lstrip("/"))
            if os.path.exists(full_path):
                try:
                    os.remove(full_path)
                except Exception as e:
                    print(f"Warning: Failed to delete image file {full_path}: {e}")
        
        return {
            "success": True,
            "message": f"Drawing {drawing_id} deleted successfully",
            "deleted_id": drawing_id,
            "deleted_label": drawing.label
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting drawing: {str(e)}")


@app.get("/export-data")
def export_data(format: str = "csv", db: Session = Depends(get_db)):
    """
    Export all collected drawing data in CSV or JSON format.
    
    Parameters:
    - format: "csv" or "json" (default: csv)
    
    Returns:
    - CSV: File download with all drawings
    - JSON: JSON response with all drawings and metadata
    """
    try:
        drawings = db.query(models.StrokeData).all()
        
        if not drawings:
            raise HTTPException(status_code=404, detail="No data to export")
        
        if format.lower() == "json":
            # JSON export
            data = []
            for drawing in drawings:
                data.append({
                    "id": drawing.id,
                    "label": drawing.label,
                    "status": drawing.status,
                    "status_name": ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
                    "coordinates": drawing.coordinates if drawing.coordinates else [],
                    "coordinates_count": len(drawing.coordinates) if drawing.coordinates else 0,
                    "draw_time": drawing.draw_time,
                    "stroke_count": drawing.stroke_count,
                    "image_path": drawing.image_path,
                    "created_at": drawing.created_at.isoformat() if drawing.created_at else None
                })
            
            # Return JSON with download headers
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return Response(
                content=json.dumps({"total": len(data), "data": data}, indent=2),
                media_type="application/json",
                headers={
                    "Content-Disposition": f"attachment; filename=stroke_data_{timestamp}.json"
                }
            )
        
        else:  # CSV format
            # Preparing CSV content
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow([
                "ID", "Label", "Condition", "Condition_Name", 
                "Points_Count", "Draw_Time_Sec", "Stroke_Count", 
                "Coordinates_JSON", "Image_Path", "Created_At"
            ])
            
            # Write data rows
            for drawing in drawings:
                coords_json = json.dumps(drawing.coordinates) if drawing.coordinates else "[]"
                writer.writerow([
                    drawing.id,
                    drawing.label,
                    drawing.status,
                    ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
                    len(drawing.coordinates) if drawing.coordinates else 0,
                    round(drawing.draw_time, 2) if drawing.draw_time else 0,
                    drawing.stroke_count,
                    coords_json,
                    drawing.image_path if drawing.image_path else "",
                    drawing.created_at.isoformat() if drawing.created_at else ""
                ])
            
            # Return CSV with download headers
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return Response(
                content=output.getvalue(),
                media_type="text/csv",
                headers={
                    "Content-Disposition": f"attachment; filename=stroke_data_{timestamp}.csv"
                }
            )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error exporting data: {str(e)}")