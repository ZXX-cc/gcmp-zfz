"""
Pydantic 数据验证模型
database/schemas.py
"""
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel


class MissionBase(BaseModel):
    """任务基础模型"""
    name: str
    device_id: UUID
    status: str = "draft"
    execution_conditions: Optional[dict] = None


class MissionCreate(MissionBase):
    """创建任务模型"""
    pass


class MissionUpdate(BaseModel):
    """更新任务模型"""
    name: Optional[str] = None
    status: Optional[str] = None
    execution_conditions: Optional[dict] = None


class Mission(MissionBase):
    """任务响应模型"""
    id: UUID
    created_time: datetime
    updated_time: datetime

    class Config:
        from_attributes = True


class MissionWithWaypoints(Mission):
    """包含航点的任务模型"""
    waypoints: List["Waypoint"] = []


class WaypointBase(BaseModel):
    """航点基础模型"""
    mission_id: UUID
    sequence: int
    command: int
    frame: int
    latitude: float
    longitude: float
    altitude: float
    param1: float = 0.0
    param2: float = 0.0
    param3: float = 0.0
    param4: float = 0.0
    autocontinue: bool = True
    action_type: str
    flight_speed: Optional[float] = None  # 该航点的飞行速度（m/s）
    photo_interval: Optional[int] = None  # 该航点的拍照间隔（秒）


class WaypointCreate(WaypointBase):
    """创建航点模型"""
    pass


class WaypointUpdate(BaseModel):
    """更新航点模型"""
    sequence: Optional[int] = None
    command: Optional[int] = None
    frame: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    altitude: Optional[float] = None
    param1: Optional[float] = None
    param2: Optional[float] = None
    param3: Optional[float] = None
    param4: Optional[float] = None
    autocontinue: Optional[bool] = None
    action_type: Optional[str] = None
    flight_speed: Optional[float] = None
    photo_interval: Optional[int] = None


class Waypoint(WaypointBase):
    """航点响应模型"""
    id: UUID
    created_time: datetime

    class Config:
        from_attributes = True
