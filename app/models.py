from sqlalchemy import Column, Integer, Text, BigInteger, Float, DateTime, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class StrokeData(Base):
    __tablename__ = "stroke_data"

    id = Column(BigInteger, primary_key=True, index=True)

    label = Column(Integer, nullable=False)

    coordinates = Column(JSONB, nullable=False, default=list)

    status = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    draw_time = Column(Float)

    stroke_count = Column(Integer, default=0)
    
    image_path = Column(Text, nullable=True)
    
class DrawingTask(Base):
    __tablename__ = "drawing_tasks"

    id = Column(Integer, primary_key=True, index=True)
    label = Column(Integer)
    status = Column(Integer)
    completed = Column(Boolean, default=False)