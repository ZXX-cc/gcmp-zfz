"""
数据库模型定义
database/models.py
"""
from datetime import datetime
from uuid import uuid4
from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Mission(Base):
    """任务模型"""
    __tablename__ = "missions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(255), nullable=False)
    device_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    status = Column(String(50), default='draft')  # draft, uploaded, executing, completed, failed
    execution_conditions = Column(JSONB, nullable=True)
    created_time = Column(DateTime, default=datetime.utcnow)
    updated_time = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    waypoints = relationship("Waypoint", back_populates="mission", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_missions_device_id', 'device_id'),
        Index('idx_missions_status', 'status'),
    )


class Waypoint(Base):
    """航点模型"""
    __tablename__ = "waypoints"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    mission_id = Column(UUID(as_uuid=True), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False)
    sequence = Column(Integer, nullable=False)
    command = Column(Integer, nullable=False)
    frame = Column(Integer, nullable=False)
    latitude = Column(Float(precision=53), nullable=False)  # DOUBLE PRECISION
    longitude = Column(Float(precision=53), nullable=False)
    altitude = Column(Float, nullable=False)
    param1 = Column(Float, default=0.0)
    param2 = Column(Float, default=0.0)
    param3 = Column(Float, default=0.0)
    param4 = Column(Float, default=0.0)
    autocontinue = Column(Boolean, default=True)
    action_type = Column(String(50), nullable=False)  # waypoint, takeoff, landing, loiter, roi, camera
    flight_speed = Column(Float, nullable=True)  # 该航点的飞行速度（m/s）
    photo_interval = Column(Integer, nullable=True)  # 该航点的拍照间隔（秒）
    created_time = Column(DateTime, default=datetime.utcnow)

    # 关系
    mission = relationship("Mission", back_populates="waypoints")

    __table_args__ = (
        Index('idx_waypoints_mission_id', 'mission_id'),
        Index('idx_waypoints_sequence', 'mission_id', 'sequence'),
    )
