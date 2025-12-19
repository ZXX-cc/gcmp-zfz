"""
WebSocket支持 - 实时推送机巢遥测数据
api/websocket_nest.py
"""
from typing import Optional
import asyncio
import threading

# 全局 sio 对象（由 app.py 设置）
sio = None

# 全局机巢遥测模块引用
_drone_nest_module: Optional['DroneNestModule'] = None

# ⭐ 保存主事件循环的引用
_main_loop: Optional[asyncio.AbstractEventLoop] = None


def set_drone_nest_module(drone_nest_module):
    """设置全局机巢遥测模块"""
    global _drone_nest_module
    _drone_nest_module = drone_nest_module

    # 注册数据更新回调
    if drone_nest_module:
        drone_nest_module.add_environment_callback(broadcast_environment_data)
        drone_nest_module.add_status_callback(broadcast_status_data)
        print("[WebSocket-Nest] ✅ 机巢遥测模块已绑定")


def set_event_loop(loop: asyncio.AbstractEventLoop):
    """
    设置主事件循环引用
    应在主线程中调用（通常在 app.py 的 startup 事件中）
    """
    global _main_loop
    _main_loop = loop
    print("[WebSocket-Nest] ✅ 已设置事件循环引用")


def get_drone_nest_module():
    """获取机巢遥测模块"""
    return _drone_nest_module


def broadcast_environment_data(data: dict):
    """
    广播机巢环境数据到所有连接的客户端
    可能在后台线程中调用

    ⭐ 包含 gcs_order 解码信息
    """
    if sio is None or _main_loop is None:
        return

    try:
        # ⭐ 转换 gcs_order_decoded 对象为字典
        if data.get("gcs_order_decoded"):
            decoded = data["gcs_order_decoded"]
            data = data.copy()  # 避免修改原始数据
            data["gcs_order_decoded"] = {
                "raw_value": decoded.raw_value,
                "hex_value": f"0x{decoded.raw_value:08X}",
                "commands": decoded.commands,
                "door_state": decoded.door_state,
                "homing": decoded.homing,
                "charging": decoded.charging,
                "estop": decoded.estop,
                "plc_ready": decoded.plc_ready,
                "allow_takeoff": decoded.allow_takeoff,
                "takeoff_in_progress": decoded.takeoff_in_progress,
                "landing_in_progress": decoded.landing_in_progress
            }

        # ⭐ 使用 run_coroutine_threadsafe 将协程提交到主循环
        future = asyncio.run_coroutine_threadsafe(
            _async_broadcast_env(data),
            _main_loop
        )

    except Exception as e:
        print(f"[WebSocket-Nest] ❌ 广播环境数据错误: {e}")


def broadcast_status_data(data: dict):
    """
    广播无人机-机巢状态数据到所有连接的客户端
    可能在后台线程中调用
    """
    if sio is None or _main_loop is None:
        return

    try:
        # ⭐ 使用 run_coroutine_threadsafe 将协程提交到主循环
        future = asyncio.run_coroutine_threadsafe(
            _async_broadcast_status(data),
            _main_loop
        )

    except Exception as e:
        print(f"[WebSocket-Nest] ❌ 广播状态数据错误: {e}")


async def _async_broadcast_env(data: dict):
    """异步广播环境数据"""
    try:
        await sio.emit('nest_environment', data)
        # 减少日志输出频率
        # print(f"[WebSocket-Nest] 📡 广播环境数据: 温度={data.get('nest_temperature')}°C")
    except Exception as e:
        print(f"[WebSocket-Nest] ❌ emit 环境数据错误: {e}")


async def _async_broadcast_status(data: dict):
    """异步广播状态数据"""
    try:
        await sio.emit('nest_status', data)
        # print(f"[WebSocket-Nest] 📡 广播状态数据: 高度={data.get('rel_alt')}m")
    except Exception as e:
        print(f"[WebSocket-Nest] ❌ emit 状态数据错误: {e}")


async def broadcast_combined_data_async():
    """
    异步广播综合数据（环境+状态+gcs_order）

    ⭐ 包含完整的 gcs_order 解析信息
    """
    if sio is None or _drone_nest_module is None:
        return

    try:
        # ⭐ 获取解码后的 gcs_order
        decoded = _drone_nest_module.get_gcs_order_decoded()
        gcs_order_info = None

        if decoded:
            gcs_order_info = {
                "raw_value": decoded.raw_value,
                "hex_value": f"0x{decoded.raw_value:08X}",
                "binary_value": f"{decoded.raw_value:032b}",
                "decoded": {
                    "commands": decoded.commands,
                    "door_state": decoded.door_state,
                    "homing": decoded.homing,
                    "charging": decoded.charging,
                    "estop": decoded.estop,
                    "plc_ready": decoded.plc_ready,
                    "allow_takeoff": decoded.allow_takeoff,
                    "takeoff_in_progress": decoded.takeoff_in_progress,
                    "landing_in_progress": decoded.landing_in_progress
                }
            }

        combined_data = {
            "environment": _drone_nest_module.get_environment_data(),
            "status": _drone_nest_module.get_uav_nest_status(),
            "weather": _drone_nest_module.get_weather_summary(),
            "statistics": _drone_nest_module.get_statistics(),
            "gcs_order": gcs_order_info  # ⭐ 新增
        }

        await sio.emit('nest_data', combined_data)
        print(f"[WebSocket-Nest] 📡 广播综合数据")

    except Exception as e:
        print(f"[WebSocket-Nest] ❌ 广播综合数据错误: {e}")


# ⭐ Socket.IO 事件处理器
async def on_connect(sid, environ):
    """客户端连接时"""
    print(f"[WebSocket-Nest] ✅ 客户端连接: {sid}")

    # 发送初始数据
    if _drone_nest_module:
        try:
            # 环境数据（包含 gcs_order 解码）
            env_data = _drone_nest_module.get_environment_data().copy()
            if env_data.get("gcs_order_decoded"):
                decoded = env_data["gcs_order_decoded"]
                env_data["gcs_order_decoded"] = {
                    "raw_value": decoded.raw_value,
                    "hex_value": f"0x{decoded.raw_value:08X}",
                    "commands": decoded.commands,
                    "door_state": decoded.door_state,
                    "homing": decoded.homing,
                    "charging": decoded.charging,
                    "estop": decoded.estop,
                    "plc_ready": decoded.plc_ready,
                    "allow_takeoff": decoded.allow_takeoff,
                    "takeoff_in_progress": decoded.takeoff_in_progress,
                    "landing_in_progress": decoded.landing_in_progress
                }

            await sio.emit('nest_environment', env_data, room=sid)
            await sio.emit('nest_status',
                          _drone_nest_module.get_uav_nest_status(),
                          room=sid)
        except Exception as e:
            print(f"[WebSocket-Nest] ⚠️ 发送初始数据失败: {e}")


async def on_disconnect(sid):
    """客户端断开时"""
    print(f"[WebSocket-Nest] ❌ 客户端断开: {sid}")


async def on_request_nest_data(sid):
    """客户端请求机巢数据"""
    print(f"[WebSocket-Nest] 📡 客户端请求机巢数据: {sid}")

    if _drone_nest_module:
        try:
            # 环境数据（包含 gcs_order 解码）
            env_data = _drone_nest_module.get_environment_data().copy()
            if env_data.get("gcs_order_decoded"):
                decoded = env_data["gcs_order_decoded"]
                env_data["gcs_order_decoded"] = {
                    "raw_value": decoded.raw_value,
                    "hex_value": f"0x{decoded.raw_value:08X}",
                    "commands": decoded.commands,
                    "door_state": decoded.door_state,
                    "homing": decoded.homing,
                    "charging": decoded.charging,
                    "estop": decoded.estop,
                    "plc_ready": decoded.plc_ready,
                    "allow_takeoff": decoded.allow_takeoff,
                    "takeoff_in_progress": decoded.takeoff_in_progress,
                    "landing_in_progress": decoded.landing_in_progress
                }

            await sio.emit('nest_environment', env_data, room=sid)
            await sio.emit('nest_status',
                          _drone_nest_module.get_uav_nest_status(),
                          room=sid)
        except Exception as e:
            print(f"[WebSocket-Nest] ⚠️ 发送数据失败: {e}")


# ⭐ 新增：客户端请求 gcs_order 解码
async def on_request_gcs_order(sid):
    """客户端请求 gcs_order 解码数据"""
    print(f"[WebSocket-Nest] 📡 客户端请求 gcs_order: {sid}")

    if _drone_nest_module:
        try:
            decoded = _drone_nest_module.get_gcs_order_decoded()

            if decoded:
                gcs_order_data = {
                    "raw_value": decoded.raw_value,
                    "hex_value": f"0x{decoded.raw_value:08X}",
                    "binary_value": f"{decoded.raw_value:032b}",
                    "decoded": {
                        "commands": decoded.commands,
                        "door_state": decoded.door_state,
                        "homing": decoded.homing,
                        "charging": decoded.charging,
                        "estop": decoded.estop,
                        "plc_ready": decoded.plc_ready,
                        "allow_takeoff": decoded.allow_takeoff,
                        "takeoff_in_progress": decoded.takeoff_in_progress,
                        "landing_in_progress": decoded.landing_in_progress
                    }
                }

                await sio.emit('gcs_order_data', gcs_order_data, room=sid)
            else:
                await sio.emit('gcs_order_data', {"error": "gcs_order 数据不可用"}, room=sid)

        except Exception as e:
            print(f"[WebSocket-Nest] ⚠️ 发送 gcs_order 失败: {e}")
            await sio.emit('gcs_order_data', {"error": str(e)}, room=sid)


def register_events(socketio_server):
    """
    注册Socket.IO事件处理器

    Args:
        socketio_server: Socket.IO服务器实例
    """
    global sio
    sio = socketio_server

    # 注册事件
    sio.on('connect', on_connect, namespace='/')
    sio.on('disconnect', on_disconnect, namespace='/')
    sio.on('request_nest_data', on_request_nest_data, namespace='/')
    sio.on('request_gcs_order', on_request_gcs_order, namespace='/')  # ⭐ 新增

    print("[WebSocket-Nest] ✅ 事件处理器已注册")
