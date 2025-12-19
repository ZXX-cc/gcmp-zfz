"""
API响应数据模型
api/models/responses.py
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class ConnectionStatus(BaseModel):
    """连接状态"""
    connected: bool
    connection_string: Optional[str] = None
    waypoint_count: int
    target_system: int
    target_component: int
    uptime: float = 0.0


class WaypointResponse(BaseModel):
    """航点响应"""
    seq: int
    command: int
    frame: int
    lat: float
    lon: float
    alt: float
    param1: float = 0.0
    param2: float = 0.0
    param3: float = 0.0
    param4: float = 0.0
    current: int = 0
    autocontinue: int = 1


class APIResponse(BaseModel):
    """通用API响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class MissionStatus(BaseModel):
    """任务状态"""
    total: int
    current: int
    loaded: bool
    uploading: bool


class NestEnvironmentResponse(BaseModel):
    """机巢环境数据响应"""
    nest_temperature: float = Field(..., description="机巢内部温度 (°C)")
    wind_direction: float = Field(..., description="风向 (0-360°)")
    wind_speed: float = Field(..., description="风速 (m/s)")
    atmospheric_pressure: float = Field(..., description="大气压力 (kPa)")
    rainfall: float = Field(..., description="降雨量 (mm/h)")
    ac_temp: int = Field(..., description="空调温度")
    gcs_order: int = Field(..., description="地面站指令")
    last_update: float = Field(..., description="最后更新时间戳")
    data_valid: bool = Field(..., description="数据有效性")


class NestStatusResponse(BaseModel):
    """机巢状态响应"""
    rel_alt: float = Field(..., description="相对地面高度 (m)")
    status: int = Field(..., description="状态标志")
    last_update: float = Field(..., description="最后更新时间戳")
    data_valid: bool = Field(..., description="数据有效性")


class WeatherSummaryResponse(BaseModel):
    """天气概况响应"""
    temperature: float = Field(..., description="温度 (°C)")
    pressure: float = Field(..., description="气压 (kPa)")
    rainfall: float = Field(..., description="降雨量 (mm/h)")
    wind_speed: float = Field(..., description="风速 (m/s)")
    wind_direction: float = Field(..., description="风向 (°)")
    valid: bool = Field(..., description="数据有效性")
    last_update: float = Field(..., description="最后更新时间")


class FlightSuitabilityResponse(BaseModel):
    """适飞性评估响应"""
    suitable: bool = Field(..., description="是否适合飞行")
    reason: str = Field(..., description="原因说明")
    wind_ok: bool = Field(..., description="风速是否合适")
    rain_ok: bool = Field(..., description="降雨量是否合适")
    wind_speed: Optional[float] = Field(None, description="当前风速")
    rainfall: Optional[float] = Field(None, description="当前降雨量")

class NestStatisticsResponse(BaseModel):
    """机巢统计信息响应"""
    env_message_count: int = Field(..., description="环境消息计数")
    status_message_count: int = Field(..., description="状态消息计数")
    env_data_valid: bool = Field(..., description="环境数据有效性")
    status_data_valid: bool = Field(..., description="状态数据有效性")
    env_callbacks: int = Field(..., description="环境回调数量")
    status_callbacks: int = Field(..., description="状态回调数量")
