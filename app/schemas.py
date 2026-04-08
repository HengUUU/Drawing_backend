from pydantic import BaseModel
from typing import List, Any, Optional
from datetime import datetime


class StrokeDataCreate(BaseModel):
    label: int
    status: int
    coordinates: List[Any]
    draw_time: Optional[float] = None


class StrokeDataResponse(BaseModel):
    id: int
    label: int
    status: int
    coordinates: List[Any]
    draw_time: Optional[float]
    stroke_count: int
    image_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
        
        
class DrawingTask(BaseModel):
    label: int
    status: int
    image_url: str