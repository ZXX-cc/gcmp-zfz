"""
连接管理路由
api/routes/connection.py
"""
from fastapi import APIRouter, Depends, HTTPException
import asyncio
from pymavlink.mavutil import mavlink

from api.models.requests import ConnectionRequest
from api.models.responses import ConnectionStatus, APIResponse
from api.dependencies import (
    get_dispatcher, set_waypoint_manager,
    get_waypoint_manager, set_dispatcher
)
from api.websocket import set_telemetry_module
from core.connection import MAVLinkConnection
from core.message_dispatcher import MessageDispatcher
from modules.waypoint_manager import WaypointManager
from modules.telemetry_module import TelemetryModule

router = APIRouter(prefix="/api", tags=["Connection"])


@router.post("/connect", response_model=APIResponse)
async def connect(request: ConnectionRequest):
    """连接到MAVLink设备"""
    try:
        dispatcher = get_dispatcher()

        # 如果已连接同一地址，直接返回
        if (dispatcher.connection.is_connected() and
                dispatcher.connection.connection_string == request.connection_string):
            waypoint_mgr = get_waypoint_manager()
            return APIResponse(
                success=True,
                message="已连接到该地址",
                data={
                    "connection_string": request.connection_string,
                    "waypoints_loaded": waypoint_mgr.get_waypoint_count()
                }
            )

        # 断开旧连接
        if dispatcher.connection.is_connected():
            dispatcher.stop()
            dispatcher.connection.disconnect()
            await asyncio.sleep(0.5)

        # 创建新连接
        connection = MAVLinkConnection(
            request.connection_string,
            request.source_system,
            request.source_component
        )

        if not connection.connect():
            raise HTTPException(status_code=500, detail="连接失败")

        dispatcher = MessageDispatcher(connection)
        set_dispatcher(dispatcher)

    except:
        # 首次连接，创建dispatcher
        connection = MAVLinkConnection(
            request.connection_string,
            request.source_system,
            request.source_component
        )

        if not connection.connect():
            raise HTTPException(status_code=500, detail="连接失败")

        dispatcher = MessageDispatcher(connection)
        set_dispatcher(dispatcher)
    # ========== 🆕 创建遥测模块 ==========
    telemetry_module = TelemetryModule(mode="real")
    set_telemetry_module(telemetry_module)

    # 注册遥测消息钩子
    dispatcher.register_hook('ATTITUDE', telemetry_module)
    dispatcher.register_hook('VFR_HUD', telemetry_module)
    dispatcher.register_hook('WIND', telemetry_module)
    dispatcher.register_hook('GLOBAL_POSITION_INT', telemetry_module)

    dispatcher.add_module(telemetry_module)
    # ===================================
    # 创建航点管理器
    waypoint_mgr = WaypointManager()
    set_waypoint_manager(waypoint_mgr)

    # 注册模块
    dispatcher.register_hook('MISSION_COUNT', waypoint_mgr)
    dispatcher.register_hook('MISSION_ITEM', waypoint_mgr)
    dispatcher.register_hook('MISSION_ITEM_INT', waypoint_mgr)
    dispatcher.register_hook('MISSION_CURRENT', waypoint_mgr)
    dispatcher.register_hook('MISSION_ACK', waypoint_mgr)
    dispatcher.register_hook('HOME_POSITION', waypoint_mgr)
    dispatcher.register_hook('MISSION_REQUEST', waypoint_mgr)
    dispatcher.register_hook('MISSION_REQUEST_INT', waypoint_mgr)

    dispatcher.add_module(waypoint_mgr)

    # 启动分发器
    dispatcher.start()

    # 等待连接稳定
    await asyncio.sleep(2)

    # ✅ 修复：发送心跳
    dispatcher.connection.master.mav.heartbeat_send(  # ← 这里改了
        mavlink.MAV_TYPE_GCS,
        mavlink.MAV_AUTOPILOT_INVALID,
        0, 0, 0
    )

    await asyncio.sleep(1)

    # 请求任务列表
    waypoint_mgr.request_mission_list(timeout=8.0)

    return APIResponse(
        success=True,
        message="连接成功",
        data={
            "connection_string": request.connection_string,
            "waypoints_loaded": waypoint_mgr.get_waypoint_count()
        }
    )


@router.post("/disconnect", response_model=APIResponse)
async def disconnect():
    """断开连接"""
    try:
        dispatcher = get_dispatcher()
        dispatcher.stop()
        dispatcher.connection.disconnect()
        set_waypoint_manager(None)
        set_telemetry_module(None)  # ← 新增

        return APIResponse(success=True, message="已断开连接")
    except:
        raise HTTPException(status_code=400, detail="未连接")


@router.get("/status", response_model=ConnectionStatus)
async def get_status():
    """获取连接状态"""
    try:
        dispatcher = get_dispatcher()
        waypoint_mgr = get_waypoint_manager()
        stats = dispatcher.get_statistics()

        return ConnectionStatus(
            connected=dispatcher.connection.is_connected(),
            connection_string=dispatcher.connection.connection_string,
            waypoint_count=waypoint_mgr.get_waypoint_count(),
            target_system=waypoint_mgr.target_system,
            target_component=waypoint_mgr.target_component,
            uptime=stats['runtime']
        )
    except:
        return ConnectionStatus(
            connected=False,
            connection_string=None,
            waypoint_count=0,
            target_system=0,
            target_component=0
        )
