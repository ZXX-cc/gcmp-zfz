"""
模式管理路由 - QuadPlane混合翼专用（固定为QUADPLANE）
api/routes/mode.py
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from api.dependencies import require_connection
from modules.mode_control import ModeControl

router = APIRouter(prefix="/api/mode", tags=["Mode Control"])

_mode_control: Optional[ModeControl] = None


def set_mode_control(module: ModeControl):
    """设置全局 mode_control 模块"""
    global _mode_control
    _mode_control = module


def get_mode_control() -> ModeControl:
    """获取 mode_control 依赖"""
    if _mode_control is None:
        raise HTTPException(status_code=503, detail="模式管理模块未初始化")
    return _mode_control


# ========== 请求模型 ==========

class SetModeRequest(BaseModel):
    mode: str = Field(..., description="模式名称或ID（如 'FBWA', 'QSTABILIZE', 'AUTO', 'QRTL'）")


class GuidedGotoRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90, description="纬度")
    lon: float = Field(..., ge=-180, le=180, description="经度")
    alt: float = Field(..., ge=0, le=10000, description="高度(米)")


class GuidedForwardRequest(BaseModel):
    distance: float = Field(..., gt=0, le=10000, description="距离(米)")


# ========== 模式查询端点 ==========

@router.get("/status")
async def get_mode_status(
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """获取模式管理状态"""
    return mode_ctrl.get_status()


@router.get("/available")
async def get_available_modes(
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """获取QuadPlane可用模式分类"""
    modes = mode_ctrl.get_available_modes()
    return {
        "vehicle_type": "QUADPLANE",
        "total": len(modes),
        "modes": modes,
        "categories": {
            "固定翼模式": ["MANUAL", "STABILIZE", "FBWA", "FBWB", "CRUISE", "AUTO", "RTL", "LOITER"],
            "垂直起降模式": ["QSTABILIZE", "QHOVER", "QLOITER", "QLAND", "QRTL"],
            "任务控制模式": ["GUIDED", "TAKEOFF", "LOITER_ALT_QLAND"],
            "调试/特技": ["ACRO", "QACRO", "AUTOTUNE", "QAUTOTUNE"],
            "其他": ["THERMAL", "AVOID_ADSB"]
        }
    }


@router.get("/current")
async def get_current_mode(
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """获取当前模式"""
    return {
        "vehicle_type": "QUADPLANE",
        "data": mode_ctrl.get_current_mode()
    }


# ========== 模式切换端点 ==========

@router.post("/set")
async def set_mode(
        request: SetModeRequest,
        _: None = Depends(require_connection),
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """
    设置飞行模式（QuadPlane混合翼）

    常用模式：
    - QSTABILIZE：垂直起飞模式 ⭐
    - FBWA：固定翼巡航模式 ⭐
    - AUTO：自动任务
    - QRTL：四旋翼返航 ⭐
    - QLAND：垂直降落
    - GUIDED：API控制引导模式

    示例：
    ```json
    {"mode": "QSTABILIZE"}
    {"mode": "FBWA"}
    {"mode": "AUTO"}
    {"mode": "QRTL"}
    ```
    """
    result = mode_ctrl.set_mode(request.mode)
    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "data": {
                "mode_id": result.get("mode_id"),
                "mode_name": result.get("mode_name"),
                "vehicle_type": "QUADPLANE"
            }
        }
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "message": result["message"],
                "available_modes": mode_ctrl.get_available_modes()
            }
        )


# ========== GUIDED模式控制端点 ==========

@router.post("/guided/goto")
async def guided_goto(
        request: GuidedGotoRequest,
        _: None = Depends(require_connection),
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """
    GUIDED模式 - 飞往指定GPS坐标

    示例：
    ```json
    {"lat": -35.363262, "lon": 149.165237, "alt": 100}
    ```
    """
    result = mode_ctrl.guided_goto(request.lat, request.lon, request.alt)
    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "data": {
                "lat": request.lat,
                "lon": request.lon,
                "alt": request.alt
            }
        }
    else:
        raise HTTPException(status_code=400, detail=result["message"])


@router.post("/guided/forward")
async def guided_forward(
        request: GuidedForwardRequest,
        _: None = Depends(require_connection),
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """
    GUIDED模式 - 向前飞行指定距离（米）

    示例：
    ```json
    {"distance": 50}
    ```
    """
    result = mode_ctrl.guided_forward(request.distance)
    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "data": {"distance": request.distance}
        }
    else:
        raise HTTPException(status_code=400, detail=result["message"])


# ========== 健康检查 ==========

@router.get("/health")
async def mode_health(
        mode_ctrl: ModeControl = Depends(get_mode_control)
):
    """模块健康检查"""
    status = mode_ctrl.get_status()
    return {
        "success": True,
        "vehicle_type": "QUADPLANE",
        "dispatcher_connected": mode_ctrl.dispatcher is not None,
        "last_ack": status.get("last_command_ack")
    }
