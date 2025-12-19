"""
飞行控制路由（精简版 - 仅核心功能）
api/routes/flight.py
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional
import logging
import time
from api.dependencies import require_connection
from api.models.responses import APIResponse
from modules.flight_control import FlightControl, AutoTakeoffState

router = APIRouter(prefix="/api/flight", tags=["Flight Control"])

# 全局飞行控制模块实例
_flight_control: Optional[FlightControl] = None

# ✅ 初始化 logger（在导入之后，router 之前）
logger = logging.getLogger(__name__)
def set_flight_control(module: FlightControl):
    """设置全局flight_control模块"""
    global _flight_control
    _flight_control = module


def get_flight_control() -> FlightControl:
    """获取flight_control依赖"""
    if _flight_control is None:
        raise HTTPException(status_code=503, detail="飞行控制模块未初始化")
    return _flight_control


# ========== 请求模型 ==========

class DisarmRequest(BaseModel):
    """上锁请求"""
    force: bool = Field(default=False, description="是否强制上锁")

class TakeoffRequest(BaseModel):
    """起飞请求"""
    altitude: float = Field(default=50.0, ge=5.0, le=500.0, description="起飞高度(米)")

# ========== 请求模型 ==========

class OneClickTakeoffRequest(BaseModel):
    """一键启航请求"""
    auto_arm: bool = Field(default=True, description="是否自动解锁（False=手动确认）")


class ManualConfirmRequest(BaseModel):
    """手动确认起飞请求"""
    allow: bool = Field(..., description="是否允许起飞")
# ========== 🛫 起飞和降落端点 ==========

@router.post("/takeoff")
async def takeoff(
        request: TakeoffRequest = TakeoffRequest(),
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    起飞到指定高度

    Args:
        altitude: 起飞高度（米，相对于起飞点，默认50米，范围5-500米）

    ⚠️ 注意：
    - 需要先解锁飞机（POST /api/flight/arm）
    - 或者使用一键启航（POST /api/flight/one-click-takeoff）
    - 确保GPS信号良好
    - 确保周围环境安全

    使用场景：
    - 手动控制起飞高度
    - 测试起飞流程
    - 配合其他控制命令
    """
    result = flight_ctrl.takeoff(altitude=request.altitude)

    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "data": {
                "altitude": request.altitude,
                "target_system": result.get("target_system")
            }
        }
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "message": result["message"]
            }
        )


@router.post("/land")
async def land(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    降落到当前位置

    ⚠️ 注意：
    - 飞机将在当前位置垂直降落
    - 自动切换到LAND模式
    - 降落过程自动控制，无需人工干预
    - 着陆后会自动上锁

    使用场景：
    - 紧急降落
    - 在当前位置结束飞行
    - 测试降落流程
    """
    result = flight_ctrl.land()

    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "data": {
                "target_system": result.get("target_system")
            }
        }
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "message": result["message"]
            }
        )


# ========== 🚀 一键启航/返航 ==========

@router.post("/one-click-takeoff")
async def one_click_takeoff(
        request: OneClickTakeoffRequest = OneClickTakeoffRequest(),
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    🚀 一键启航（支持手动/自动模式）

    Args:
        auto_arm: 是否自动解锁
            - True: 自动解锁（默认）
            - False: 手动确认起飞

    流程（auto_arm=True）：
    1. 等待机巢信号 → 2. 自动解锁 → 3. 完成

    流程（auto_arm=False）：
    1. 等待机巢信号 → 2. 等待前端确认 → 3. 解锁 → 4. 完成
    """
    result = flight_ctrl.start_auto_takeoff_flow(auto_arm=request.auto_arm)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result)

    return {
        "success": True,
        "message": result["message"],
        "data": {
            "state": result["state"],
            "auto_arm": request.auto_arm,
            "mission_count": flight_ctrl.mission_count
        }
    }


@router.post("/confirm-takeoff")
async def confirm_takeoff(
        request: ManualConfirmRequest,
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    ✅ 手动确认起飞

    Args:
        allow: True=允许起飞, False=拒绝起飞

    注意：
    - 只能在 WAITING_MANUAL_CONFIRM 状态下调用
    - 拒绝后任务将标记为失败
    """
    result = flight_ctrl.confirm_manual_takeoff(allow=request.allow)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result)

    return {
        "success": True,
        "message": result["message"],
        "data": {
            "action": "允许起飞" if request.allow else "拒绝起飞"
        }
    }

@router.get("/one-click-takeoff/status")
async def get_one_click_takeoff_status(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    📊 查询一键启航状态

    返回：
    - state: 当前状态
    - waiting_confirm: 是否等待手动确认
    - auto_arm_mode: 当前模式（True=自动，False=手动）
    """
    status = flight_ctrl.get_auto_takeoff_status()

    return {
        "success": True,
        "data": status
    }


@router.post("/one-click-takeoff/sync")
async def one_click_takeoff_sync(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    🚀 一键启航（同步模式 - 阻塞直到完成）

    ⚠️ 此API会阻塞最多60秒

    适用场景：
    - 测试脚本
    - 需要等待完成的场景
    """
    # 启动流程
    start_result = flight_ctrl.start_auto_takeoff_flow()
    if not start_result["success"]:
        raise HTTPException(status_code=400, detail=start_result)

    # 阻塞等待完成
    result = flight_ctrl.wait_for_auto_takeoff_complete(timeout=60.0)

    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "data": {
                "state": result["state"]
            }
        }
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "message": result["message"],
                "state": result["state"],
                "error": flight_ctrl.auto_takeoff_error
            }
        )


@router.post("/one-click-takeoff/cancel")
async def cancel_one_click_takeoff(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    ❌ 取消一键启航

    将状态重置为 IDLE
    """
    flight_ctrl.auto_takeoff_state = AutoTakeoffState.IDLE
    flight_ctrl.auto_takeoff_event.set()

    return {
        "success": True,
        "message": "一键启航已取消"
    }
@router.post("/one-click-return")
async def one_click_return(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    🏠 一键返航

    自动执行：
    - 切换到RTL模式（自动返回起飞点并降落）

    ⚠️ 注意：
    - 飞机将返回起飞点（Home位置）
    - 到达起飞点后将自动降落
    """
    result = flight_ctrl.one_click_return()

    if result["success"]:
        return {
            "success": True,
            "message": result["message"],
            "steps": result["steps"]
        }
    else:
        raise HTTPException(
            status_code=400,
            detail={
                "message": result["message"],
                "steps": result["steps"]
            }
        )


# ========== ⚙️ 基础控制 ==========

@router.get("/status")
async def get_status(
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """获取飞行控制状态"""
    return flight_ctrl.get_status()


@router.post("/arm", response_model=APIResponse)
async def arm_vehicle(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    解锁飞机

    ⚠️ 注意：解锁前请确保飞机处于安全状态
    """
    success = flight_ctrl.arm()

    if success:
        return APIResponse(success=True, message="解锁命令已发送")
    else:
        raise HTTPException(status_code=500, detail="解锁命令发送失败")


@router.post("/disarm", response_model=APIResponse)
async def disarm_vehicle(
        request: DisarmRequest = DisarmRequest(),
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    上锁飞机

    Args:
        force: 是否强制上锁（慎用）
    """
    success = flight_ctrl.disarm(force=request.force)

    if success:
        msg = "强制上锁命令已发送" if request.force else "上锁命令已发送"
        return APIResponse(success=True, message=msg)
    else:
        raise HTTPException(status_code=500, detail="上锁命令发送失败")

@router.get("/task/status")
async def get_task_status(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    📊 当前任务执行状态（统一查询）
    - state: IDLE/WAITING_NEST_READY/WAITING_NEST_REQUEST/EXECUTING/COMPLETED/FAILED/ENDED
    - started_at/completed_at/ended_at: Unix 时间戳
    """
    return {
        "success": True,
        "data": flight_ctrl.get_auto_takeoff_status()
    }


@router.post("/cancel-task")
async def cancel_task(
        _: None = Depends(require_connection),
        flight_ctrl: FlightControl = Depends(get_flight_control)
):
    """
    🛑 取消当前任务并恢复到空闲状态

    功能：
    - 如果任务正在执行，发送返航命令
    - 重置任务状态为 IDLE
    - 更新数据库任务状态为 cancelled

    适用场景：
    - 用户主动取消任务
    - 任务异常需要中止
    """
    try:
        logger.info("🛑 收到取消任务请求")

        # 获取当前任务状态
        current_state = flight_ctrl.auto_takeoff_state

        logger.info(f"📊 当前任务状态: {current_state.name}")

        # 如果已经是空闲状态，直接返回
        if current_state == AutoTakeoffState.IDLE:
            return {
                "success": True,
                "message": "任务已处于空闲状态",
                "data": {"state": "IDLE"}
            }

        # 如果任务正在执行，先发送返航命令
        if current_state == AutoTakeoffState.COMPLETED:
            try:
                logger.info("📡 发送返航命令...")
                return_result = flight_ctrl.one_click_return()

                if return_result["success"]:
                    logger.info("✅ 返航命令已发送")
                else:
                    logger.warning(f"⚠️ 返航命令发送失败: {return_result['message']}")
            except Exception as e:
                logger.warning(f"⚠️ 发送返航命令异常: {e}")

        # 重置状态为 IDLE
        flight_ctrl.auto_takeoff_state = AutoTakeoffState.IDLE
        flight_ctrl.auto_takeoff_error = "任务已取消"
        flight_ctrl.auto_takeoff_ended_at = time.time()
        flight_ctrl.auto_takeoff_event.set()

        logger.info("✅ 任务已取消，状态已恢复到 IDLE")

        return {
            "success": True,
            "message": "任务已取消",
            "data": {
                "state": "IDLE"
            }
        }

    except Exception as e:
        logger.error(f"❌ 取消任务失败: {e}")
        return {
            "success": False,
            "message": f"取消任务失败: {str(e)}"
        }
