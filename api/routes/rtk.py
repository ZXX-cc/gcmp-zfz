"""
RTK控制API路由
api/routes/rtk.py
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from api.dependencies import get_rtk_module
from api.models.responses import APIResponse

router = APIRouter(prefix="/api/rtk", tags=["RTK"])


class NTRIPConfigModel(BaseModel):
    """NTRIP配置模型"""
    host: str
    port: int
    mountpoint: str
    username: str
    password: str
    enabled: bool = True


@router.get("/status")
async def get_rtk_status():
    """获取RTK状态"""
    try:
        rtk_module = get_rtk_module()
        status = rtk_module.get_rtk_status()

        return {
            "success": True,
            "data": status
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/config")
async def set_ntrip_config(config: NTRIPConfigModel):
    """设置NTRIP配置"""
    try:
        rtk_module = get_rtk_module()
        success = rtk_module.set_config(config.dict())

        return APIResponse(
            success=success,
            message="RTK配置已更新" if success else "RTK配置更新失败",
            data={"config": config.dict()}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/start")
async def start_rtk():
    """启动RTK"""
    try:
        rtk_module = get_rtk_module()
        success = rtk_module.start_ntrip()

        # ⭐ 获取详细状态
        status = rtk_module.get_rtk_status()

        if success:
            return APIResponse(
                success=True,
                message="RTK已启动",
                data=status
            )
        else:
            # 返回详细的错误信息
            error_msg = status.get('connection_error') or "启动失败"
            return APIResponse(
                success=False,
                message=f"RTK启动失败: {error_msg}",
                data=status
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stop")
async def stop_rtk():
    """停止RTK"""
    try:
        rtk_module = get_rtk_module()
        rtk_module.stop_ntrip(reason="用户手动停止")  # ⭐ 传入停止原因

        return APIResponse(
            success=True,
            message="RTK已停止"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/config")
async def get_ntrip_config():
    """获取当前NTRIP配置（隐藏密码）"""
    try:
        rtk_module = get_rtk_module()
        config = rtk_module.ntrip_config.copy()

        # 隐藏敏感信息
        if 'password' in config:
            config['password'] = '******'

        return {
            "success": True,
            "data": config
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
