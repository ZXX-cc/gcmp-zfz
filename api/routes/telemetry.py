"""
遥测数据路由
api/routes/telemetry.py
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.models.responses import APIResponse
from api.dependencies import get_dispatcher
from api.websocket import get_telemetry_module

router = APIRouter(prefix="/api", tags=["Telemetry"])


class SetModeRequest(BaseModel):
    """设置模式请求"""
    mode: str  # 'real' 或 'simulated'


@router.get("/plane")
async def get_plane_state():
    """获取当前飞机状态"""
    telemetry_module = get_telemetry_module()
    if not telemetry_module:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")

    return telemetry_module.get_telemetry_data()


@router.get("/connection")
async def get_connection_status():
    """获取连接状态"""
    telemetry_module = get_telemetry_module()
    if not telemetry_module:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")

    return telemetry_module.get_connection_status()


@router.post("/mode/real", response_model=APIResponse)
async def set_real_mode():
    """切换到真实数据模式"""
    telemetry_module = get_telemetry_module()
    if not telemetry_module:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")

    success = telemetry_module.set_mode("real")

    if success:
        return APIResponse(
            success=True,
            message="已切换到真实数据模式",
            data={"mode": "real"}
        )
    else:
        raise HTTPException(status_code=400, detail="模式切换失败")


@router.post("/mode/simulated", response_model=APIResponse)
async def set_simulated_mode():
    """切换到模拟数据模式"""
    telemetry_module = get_telemetry_module()
    if not telemetry_module:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")

    success = telemetry_module.set_mode("simulated")

    if success:
        return APIResponse(
            success=True,
            message="已切换到模拟数据模式",
            data={"mode": "simulated"}
        )
    else:
        raise HTTPException(status_code=400, detail="模式切换失败")


@router.get("/mode")
async def get_current_mode():
    """获取当前数据模式"""
    telemetry_module = get_telemetry_module()
    if not telemetry_module:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")

    return {
        "current_mode": telemetry_module.mode,
        "connection_status": telemetry_module.telemetry_data["connection_status"]
    }


@router.post("/mode", response_model=APIResponse)
async def set_mode(request: SetModeRequest):
    """设置数据模式（通用接口）"""
    telemetry_module = get_telemetry_module()
    if not telemetry_module:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")

    if request.mode not in ["real", "simulated"]:
        raise HTTPException(status_code=400, detail="无效的模式，只支持 'real' 或 'simulated'")

    success = telemetry_module.set_mode(request.mode)

    if success:
        return APIResponse(
            success=True,
            message=f"已切换到{request.mode}模式",
            data={"mode": request.mode}
        )
    else:
        raise HTTPException(status_code=400, detail="模式切换失败")
