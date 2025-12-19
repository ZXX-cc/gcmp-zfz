"""
API请求数据模型
api/models/requests.py
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class ConnectionRequest(BaseModel):
    """连接请求"""
    connection_string: str = Field(..., example="udp:127.0.0.1:14550")
    source_system: int = Field(255, example=255)
    source_component: int = Field(0, example=0)


class WaypointCreate(BaseModel):
    """创建航点"""
    lat: float = Field(..., description="纬度")
    lon: float = Field(..., description="经度")
    alt: Optional[float] = Field(100, description="高度(米)")
    command: int = Field(16, description="MAVLink命令类型")
    frame: int = Field(3, description="坐标系")

    # 扩展属性
    param1: Optional[float] = Field(0.0, description="参数1-延迟时间/接受半径等")
    param2: Optional[float] = Field(0.0, description="参数2")
    param3: Optional[float] = Field(0.0, description="参数3")
    param4: Optional[float] = Field(0.0, description="参数4-偏航角等")
    autocontinue: Optional[int] = Field(1, description="是否自动继续")

    # 业务属性
    action_type: Optional[str] = Field("waypoint", description="动作类型")
    flight_speed: Optional[float] = Field(None, description="飞行速度(m/s)")
    photo_interval: Optional[float] = Field(None, description="拍照间隔(秒)")
    stay_time: Optional[float] = Field(None, description="悬停时间(秒)")
    gimbal_pitch: Optional[float] = Field(None, description="云台俯仰角")

class WaypointUpdate(BaseModel):
    """更新航点"""
    lat: Optional[float] = None
    lon: Optional[float] = None
    alt: Optional[float] = None


class WaypointBatch(BaseModel):
    """批量航点"""
    waypoints: List[WaypointCreate]


class SetCurrentWaypoint(BaseModel):
    """设置当前航点"""
    waypoint: int = Field(..., ge=0)
    reset: bool = Field(False)


class SaveRequest(BaseModel):
    """保存请求"""
    filename: str = Field(..., example="waypoints.json")
    format: str = Field("json", example="json")
