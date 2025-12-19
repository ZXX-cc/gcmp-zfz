"""
云台控制路由
api/routes/gimbal.py
"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from typing import Optional

from api.dependencies import get_gimbal_control
from modules.gimbal_control import GimbalControl, VLKRecordMode, VLKSensor, VLKTrackTemplateSize

router = APIRouter(prefix="/gimbal", tags=["Gimbal Control 云台控制"])


# ==================== 请求模型 ====================

class ConnectRequest(BaseModel):
    """连接请求"""
    ip: Optional[str] = Field(None, description="云台 IP 地址")
    port: Optional[int] = Field(None, description="云台端口")
    timeout: float = Field(5.0, description="连接超时时间（秒）")


class MoveRequest(BaseModel):
    """移动请求"""
    yaw_speed: int = Field(0, ge=-16383, le=16383, description="水平旋转速度（正值向右）")
    pitch_speed: int = Field(0, ge=-16383, le=16383, description="俯仰速度（正值向上）")


class TurnToRequest(BaseModel):
    """转向请求"""
    yaw: float = Field(..., description="水平角度（度）")
    pitch: float = Field(..., description="俯仰角度（度）")


class ZoomRequest(BaseModel):
    """变焦请求"""
    speed: int = Field(5, ge=1, le=8, description="变焦速度 (1-8)")


class TrackRequest(BaseModel):
    """跟踪请求"""
    x: int = Field(..., description="目标框左上角 X 坐标")
    y: int = Field(..., description="目标框左上角 Y 坐标")
    width: int = Field(..., description="目标框宽度")
    height: int = Field(..., description="目标框高度")
    template_size: int = Field(0, description="跟踪模板尺寸 (0=自动, 32, 64, 128)")
    sensor: int = Field(0, description="传感器类型 (0=可见光1, 1=红外)")


class RecordModeRequest(BaseModel):
    """录制模式请求"""
    mode: int = Field(..., ge=0, le=2, description="模式 (0=无, 1=拍照, 2=录像)")


# ==================== 状态接口 ====================

@router.get("/status", summary="获取云台状态")
async def get_status(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """获取云台控制模块的当前状态"""
    return {
        "code": 0,
        "message": "success",
        "data": gimbal.get_status()
    }


@router.get("/is_connected", summary="检查连接状态")
async def is_connected(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """检查是否已连接到云台设备"""
    connected = gimbal.is_connected()
    return {
        "code": 0,
        "message": "success",
        "data": {"connected": connected}
    }


# ==================== 连接管理接口 ====================

@router.post("/initialize", summary="初始化 SDK")
async def initialize(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """初始化云台控制 SDK"""
    result = gimbal.initialize()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"],
        "data": {"version": result.get("version", "")}
    }


@router.post("/connect", summary="连接云台设备")
async def connect(
    request: ConnectRequest,
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """连接到云台设备"""
    result = gimbal.connect(
        ip=request.ip,
        port=request.port,
        timeout=request.timeout
    )
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/disconnect", summary="断开连接")
async def disconnect(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """断开与云台设备的连接"""
    result = gimbal.disconnect()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


# ==================== 云台移动接口 ====================

@router.post("/move", summary="云台移动")
async def move(
    request: MoveRequest,
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """
    控制云台移动
    - yaw_speed: 水平速度，正值向右，负值向左
    - pitch_speed: 俯仰速度，正值向上，负值向下
    """
    result = gimbal.move(request.yaw_speed, request.pitch_speed)
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/stop", summary="停止移动")
async def stop(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """停止云台移动"""
    result = gimbal.stop()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/home", summary="云台归位")
async def home(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """云台回到初始位置"""
    result = gimbal.home()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/turn_to", summary="云台转向")
async def turn_to(
    request: TurnToRequest,
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """控制云台转向指定角度"""
    result = gimbal.turn_to(request.yaw, request.pitch)
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


# ==================== 变焦接口 ====================

@router.post("/zoom_in", summary="放大")
async def zoom_in(
    request: ZoomRequest = ZoomRequest(),
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """开始放大（Zoom In）"""
    result = gimbal.zoom_in(request.speed)
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/zoom_out", summary="缩小")
async def zoom_out(
    request: ZoomRequest = ZoomRequest(),
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """开始缩小（Zoom Out）"""
    result = gimbal.zoom_out(request.speed)
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/stop_zoom", summary="停止变焦")
async def stop_zoom(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """停止变焦"""
    result = gimbal.stop_zoom()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


# ==================== 跟踪接口 ====================

@router.post("/track/start", summary="开始跟踪")
async def start_track(
    request: TrackRequest,
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """
    开始跟踪目标
    - x, y: 目标框左上角坐标
    - width, height: 目标框尺寸
    - template_size: 0=自动, 32, 64, 128
    - sensor: 0=可见光1, 1=红外
    """
    try:
        template_size = VLKTrackTemplateSize(request.template_size)
    except ValueError:
        template_size = VLKTrackTemplateSize.AUTO

    try:
        sensor = VLKSensor(request.sensor)
    except ValueError:
        sensor = VLKSensor.VISIBLE1

    result = gimbal.start_track(
        x=request.x,
        y=request.y,
        width=request.width,
        height=request.height,
        template_size=template_size,
        sensor=sensor
    )
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/track/stop", summary="停止跟踪")
async def stop_track(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """停止目标跟踪"""
    result = gimbal.stop_track()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


# ==================== 拍摄接口 ====================

@router.post("/photo", summary="拍照")
async def take_photo(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """拍照"""
    result = gimbal.take_photo()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/record/start", summary="开始录像")
async def start_recording(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """开始录像"""
    result = gimbal.start_recording()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.post("/record/stop", summary="停止录像")
async def stop_recording(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """停止录像"""
    result = gimbal.stop_recording()
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


@router.get("/record/status", summary="获取录像状态")
async def get_recording_status(gimbal: GimbalControl = Depends(get_gimbal_control)):
    """获取当前录像状态"""
    is_recording = gimbal.is_recording()
    record_mode = gimbal.get_record_mode()
    return {
        "code": 0,
        "message": "success",
        "data": {
            "is_recording": is_recording,
            "record_mode": record_mode
        }
    }


@router.post("/record/mode", summary="设置录制模式")
async def set_record_mode(
    request: RecordModeRequest,
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """设置录制模式：0=无, 1=拍照, 2=录像"""
    try:
        mode = VLKRecordMode(request.mode)
    except ValueError:
        mode = VLKRecordMode.NONE

    result = gimbal.set_record_mode(mode)
    return {
        "code": 0 if result["success"] else -1,
        "message": result["message"]
    }


# ==================== 快捷操作接口 ====================

@router.post("/quick/left", summary="向左移动")
async def quick_move_left(
    speed: int = Query(3000, ge=1, le=16383, description="移动速度"),
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """快捷操作：向左移动"""
    result = gimbal.move(-speed, 0)
    return {"code": 0 if result["success"] else -1, "message": result["message"]}


@router.post("/quick/right", summary="向右移动")
async def quick_move_right(
    speed: int = Query(3000, ge=1, le=16383, description="移动速度"),
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """快捷操作：向右移动"""
    result = gimbal.move(speed, 0)
    return {"code": 0 if result["success"] else -1, "message": result["message"]}


@router.post("/quick/up", summary="向上移动")
async def quick_move_up(
    speed: int = Query(3000, ge=1, le=16383, description="移动速度"),
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """快捷操作：向上移动"""
    result = gimbal.move(0, speed)
    return {"code": 0 if result["success"] else -1, "message": result["message"]}


@router.post("/quick/down", summary="向下移动")
async def quick_move_down(
    speed: int = Query(3000, ge=1, le=16383, description="移动速度"),
    gimbal: GimbalControl = Depends(get_gimbal_control)
):
    """快捷操作：向下移动"""
    result = gimbal.move(0, -speed)
    return {"code": 0 if result["success"] else -1, "message": result["message"]}
