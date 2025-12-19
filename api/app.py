"""
FastAPI应用主入口 - 整合机巢遥测WebSocket支持 + 飞行控制 + 飞行模式实时同步 + RTK定位 + 云台控制
api/app.py
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import socketio
import asyncio

from api.routes import connection, waypoint, mission, telemetry, nest_telemetry, flight, mode, rtk, gimbal  # ⭐ 新增 gimbal
from api import websocket as ws_module
from api import websocket_nest as ws_nest_module

# ✅ 先创建 Socket.IO 服务器
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=False,
    engineio_logger=False
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ⭐ 启动时：获取事件循环并设置到 websocket_nest 模块
    loop = asyncio.get_running_loop()
    ws_nest_module.set_event_loop(loop)
    print("[App] ✅ 已设置事件循环到 websocket_nest")

    # ⭐ 启动飞行模式实时同步任务
    asyncio.create_task(emit_flight_mode_updates())
    print("[App] ✅ 已启动飞行模式实时同步")

    # ⭐ 启动RTK状态推送任务
    asyncio.create_task(emit_rtk_status_updates())
    print("[App] ✅ 已启动RTK状态推送")

    # ⭐ 初始化云台控制模块
    await init_gimbal_control()

    yield

    # 关闭时清理
    print("[App] 🛑 应用关闭中...")
    await cleanup_gimbal_control()


# ⭐ 新增：云台控制模块初始化
async def init_gimbal_control():
    """初始化云台控制模块"""
    try:
        from modules.gimbal_control import GimbalControl
        from api.dependencies import set_gimbal_control

        gimbal_control = GimbalControl(
            sdk_dir="C:/workspace/ViewLink-SDK-2025/bin/win64",
            gimbal_ip="192.168.1.119",
            gimbal_port=2000
        )

        # 设置到依赖注入
        set_gimbal_control(gimbal_control)

        # 初始化 SDK
        init_result = gimbal_control.initialize()
        if init_result["success"]:
            print(f"[App] ✅ 云台SDK初始化成功，版本: {init_result['version']}")

            # 自动连接云台
            conn_result = gimbal_control.connect()
            if conn_result["success"]:
                print("[App] ✅ 云台连接成功")
            else:
                print(f"[App] ⚠️ 云台连接失败: {conn_result['message']}")
        else:
            print(f"[App] ⚠️ 云台SDK初始化失败: {init_result['message']}")

    except Exception as e:
        print(f"[App] ❌ 云台模块初始化异常: {e}")


# ⭐ 新增：云台控制模块清理
async def cleanup_gimbal_control():
    """清理云台控制模块"""
    try:
        from api.dependencies import get_gimbal_control_optional

        gimbal_control = get_gimbal_control_optional()
        if gimbal_control:
            gimbal_control.uninitialize()
            print("[App] ✅ 云台模块已清理")
    except Exception as e:
        print(f"[App] ❌ 云台模块清理失败: {e}")


# 创建FastAPI应用
app = FastAPI(
    title="MAVLink Waypoint Manager & Telemetry API with RTK & Gimbal",
    description="基于观察者模式的MAVLink航点管理和遥测系统 (含机巢遥测 + 飞行控制 + RTK定位 + 云台控制)",
    version="2.5.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# 注册路由
app.include_router(connection.router)
app.include_router(waypoint.router)
app.include_router(mission.router)
app.include_router(telemetry.router)
app.include_router(nest_telemetry.router)
app.include_router(flight.router)
app.include_router(mode.router)
app.include_router(rtk.router)
app.include_router(gimbal.router)  # ⭐ 新增


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "MAVLink Waypoint Manager & Telemetry API with RTK & Gimbal",
        "version": "2.5.0",
        "docs": "/docs",
        "health": "/health",
        "websocket": "/socket.io/",
        "features": [
            "航点管理",
            "遥测数据",
            "机巢环境监测",
            "飞行控制",
            "飞行模式实时同步",
            "RTK高精度定位",
            "云台控制",  # ⭐ 新增
            "WebSocket实时推送"
        ]
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    from api.dependencies import (
        _telemetry_module, _drone_nest_module,
        _flight_control, _rtk_module, _gimbal_control  # ⭐ 新增
    )

    # 检查云台连接状态
    gimbal_connected = False
    if _gimbal_control:
        try:
            gimbal_connected = _gimbal_control.is_connected()
        except:
            pass

    return {
        "status": "healthy",
        "telemetry_module": _telemetry_module is not None,
        "nest_module": _drone_nest_module is not None,
        "flight_control": _flight_control is not None,
        "rtk_module": _rtk_module is not None,
        "gimbal_control": _gimbal_control is not None,  # ⭐ 新增
        "gimbal_connected": gimbal_connected,  # ⭐ 新增
        "websocket_loop_set": ws_nest_module._main_loop is not None
    }


@app.options("/{full_path:path}")
async def options_handler(full_path: str):
    """处理所有OPTIONS预检请求"""
    return {"message": "OK"}


async def emit_flight_mode_updates():
    """✅ 统一从 FlightControl 获取所有状态"""
    print("[WebSocket] 🚀 飞行模式实时同步任务已启动")

    last_mode = None
    last_armed = None
    error_count = 0

    while True:
        try:
            telemetry_module = ws_module.get_telemetry_module()
            flight_control = ws_module.get_flight_control()

            if not telemetry_module or not flight_control:
                if error_count == 0:
                    print("[WebSocket] ⚠️ 模块未初始化，等待中...")
                error_count += 1
                await asyncio.sleep(0.1)
                continue

            error_count = 0

            current_mode = flight_control.current_mode_name or "UNKNOWN"
            is_armed = flight_control.is_armed

            telemetry_data = telemetry_module.get_telemetry_data()
            if telemetry_data:
                telemetry_data['flight_mode'] = current_mode
                telemetry_data['is_armed'] = is_armed

                await sio.emit('plane_data', telemetry_data)

            await asyncio.sleep(0.3)

        except Exception as e:
            error_count += 1
            if error_count <= 3:
                print(f"[WebSocket] ❌ 推送数据时出错 ({error_count}): {e}")
            if error_count == 3:
                print("[WebSocket] ⚠️ 错误日志已抑制（超过3次）")


async def emit_rtk_status_updates():
    """推送RTK状态到WebSocket客户端"""
    print("[WebSocket] 🛰️ RTK状态推送任务已启动")

    error_count = 0

    while True:
        try:
            from api.dependencies import _rtk_module

            if _rtk_module:
                rtk_status = _rtk_module.get_rtk_status()
                await sio.emit('rtk_status', rtk_status)

            await asyncio.sleep(1.0)

        except Exception as e:
            error_count += 1
            if error_count <= 3:
                print(f"[WebSocket] ❌ RTK推送出错 ({error_count}): {e}")
            if error_count == 3:
                print("[WebSocket] ⚠️ RTK错误日志已抑制")
            await asyncio.sleep(1.0)


@sio.event
async def connect(sid, environ):
    """客户端连接事件"""
    print(f"[WebSocket] ✅ 客户端连接: {sid}")

    await sio.emit('connected', {
        'message': 'WebSocket connected',
        'sid': sid,
        'features': ['plane_data', 'flight_mode_sync', 'arm_control', 'rtk_status', 'gimbal_control']  # ⭐ 新增
    }, room=sid)

    # 发送初始数据
    try:
        telemetry_module = ws_module.get_telemetry_module()
        flight_control = ws_module.get_flight_control()

        if telemetry_module and flight_control:
            telemetry_data = telemetry_module.get_telemetry_data()
            combined_data = {
                **telemetry_data,
                "flight_mode": flight_control.current_mode_name or "UNKNOWN",
                "is_armed": flight_control.is_armed
            }
            await sio.emit('plane_data', combined_data, room=sid)
            print(f"[WebSocket] 📡 已向 {sid} 发送初始数据")

        # 发送RTK初始状态
        from api.dependencies import _rtk_module
        if _rtk_module:
            rtk_status = _rtk_module.get_rtk_status()
            await sio.emit('rtk_status', rtk_status, room=sid)
            print(f"[WebSocket] 🛰️ 已向 {sid} 发送RTK初始状态")

        # ⭐ 发送云台初始状态
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            gimbal_status = _gimbal_control.get_status()
            await sio.emit('gimbal_status', gimbal_status, room=sid)
            print(f"[WebSocket] 🎥 已向 {sid} 发送云台初始状态")

    except Exception as e:
        print(f"[WebSocket] ❌ 发送初始数据失败: {e}")


@sio.event
async def disconnect(sid):
    """客户端断开事件"""
    print(f"[WebSocket] ❌ 客户端断开: {sid}")


@sio.event
async def request_data(sid):
    """客户端手动请求数据"""
    print(f"[WebSocket] 📡 客户端请求数据: {sid}")

    telemetry_module = ws_module.get_telemetry_module()
    flight_control = ws_module.get_flight_control()
    mode_control = ws_module.get_mode_control()

    if telemetry_module and mode_control:
        telemetry_data = telemetry_module.get_telemetry_data()
        mode_info = mode_control.get_current_mode()

        combined_data = {
            **telemetry_data,
            "flight_mode": mode_info.get("mode_name", "UNKNOWN"),
            "is_armed": flight_control.is_armed_status() if flight_control else False
        }
        await sio.emit('plane_data', combined_data, room=sid)
    else:
        await sio.emit('error', {'message': '模块未初始化'}, room=sid)


# ==================== ⭐ 云台 WebSocket 事件 ====================

@sio.event
async def gimbal_move(sid, data):
    """WebSocket 云台移动控制"""
    try:
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            yaw_speed = data.get('yaw_speed', 0)
            pitch_speed = data.get('pitch_speed', 0)
            result = _gimbal_control.move(yaw_speed, pitch_speed)
            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


@sio.event
async def gimbal_stop(sid, data=None):
    """WebSocket 云台停止"""
    try:
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            result = _gimbal_control.stop()
            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


@sio.event
async def gimbal_zoom(sid, data):
    """WebSocket 云台变焦控制"""
    try:
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            action = data.get('action', 'stop')  # 'in', 'out', 'stop'
            speed = data.get('speed', 5)

            if action == 'in':
                result = _gimbal_control.zoom_in(speed)
            elif action == 'out':
                result = _gimbal_control.zoom_out(speed)
            else:
                result = _gimbal_control.stop_zoom()

            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


@sio.event
async def gimbal_home(sid, data=None):
    """WebSocket 云台归位"""
    try:
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            result = _gimbal_control.home()
            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


@sio.event
async def gimbal_track(sid, data):
    """WebSocket 云台跟踪控制"""
    try:
        from api.dependencies import _gimbal_control

        if _gimbal_control:
            action = data.get('action', 'stop')  # 'start', 'stop'

            if action == 'start':
                x = data.get('x', 0)
                y = data.get('y', 0)
                width = data.get('width', 64)
                height = data.get('height', 64)
                result = _gimbal_control.start_track(x, y, width, height)
            else:
                result = _gimbal_control.stop_track()

            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


@sio.event
async def gimbal_photo(sid, data=None):
    """WebSocket 拍照"""
    try:
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            result = _gimbal_control.take_photo()
            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


@sio.event
async def gimbal_record(sid, data):
    """WebSocket 录像控制"""
    try:
        from api.dependencies import _gimbal_control
        if _gimbal_control:
            action = data.get('action', 'stop')  # 'start', 'stop'

            if action == 'start':
                result = _gimbal_control.start_recording()
            else:
                result = _gimbal_control.stop_recording()

            await sio.emit('gimbal_response', result, room=sid)
        else:
            await sio.emit('gimbal_response', {'success': False, 'message': '云台模块未初始化'}, room=sid)
    except Exception as e:
        await sio.emit('gimbal_response', {'success': False, 'message': str(e)}, room=sid)


# ✅ 将 sio 暴露给 websocket 模块
ws_module.sio = sio
ws_nest_module.sio = sio

# ✅ 创建 Socket.IO ASGI 应用
socket_app = socketio.ASGIApp(
    sio,
    app,
    socketio_path='socket.io'
)


if __name__ == "__main__":
    import uvicorn
    print("🚀 启动服务器...")
    print("📡 HTTP API: http://0.0.0.0:8000")
    print("🔌 WebSocket: ws://0.0.0.0:8000/socket.io/")
    print("📚 API文档: http://0.0.0.0:8000/docs")
    print("\n✅ 已启用功能:")
    print("  - 飞机遥测 (plane_data)")
    print("  - 机巢环境监测 (nest_environment)")
    print("  - 机巢状态 (nest_status)")
    print("  - 机巢综合数据 (nest_data)")
    print("  - 飞行控制 (flight_control)")
    print("  - 飞行模式实时同步 (flight_mode_sync)")
    print("  - RTK高精度定位 (rtk_status) 🛰️")
    print("  - 云台控制 (gimbal_control) 🎥 NEW")  # ⭐ 新增

    uvicorn.run(socket_app, host="0.0.0.0", port=8000, log_level="info")
