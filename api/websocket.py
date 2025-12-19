"""
WebSocket支持 - 实时推送遥测数据
api/websocket.py
"""
from typing import Optional
import api.dependencies as deps  # ⭐ 改为导入模块本身

# ✅ 全局 sio 对象（由 app.py 设置）
sio = None


def get_telemetry_module():
    """获取遥测模块实例（动态获取）"""
    return deps._telemetry_module  # ⭐ 每次调用时从 deps 模块获取最新值


def get_flight_control():
    """获取飞行控制模块实例（动态获取）"""
    return deps._flight_control

def set_telemetry_module(telemetry_module):
    """
    设置全局遥测模块（已废弃，现在使用 dependencies 管理）
    保留此函数是为了向后兼容
    """
    if telemetry_module:
        telemetry_module.add_callback(broadcast_telemetry_data)
        print("[WebSocket] ✅ 遥测模块已绑定")


def broadcast_telemetry_data(data: dict):
    """广播遥测数据到所有连接的客户端"""
    if sio is None:
        return

    try:
        import asyncio

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        if loop.is_running():
            asyncio.create_task(_async_broadcast(data))
        else:
            loop.run_until_complete(_async_broadcast(data))

    except Exception as e:
        print(f"[WebSocket] ❌ 广播数据错误: {e}")


async def _async_broadcast(data: dict):
    """异步广播函数"""
    try:
        await sio.emit('plane_data', data)
    except Exception as e:
        print(f"[WebSocket] ❌ emit 错误: {e}")
