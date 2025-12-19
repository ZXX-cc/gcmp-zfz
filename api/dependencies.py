"""
FastAPI依赖注入
api/dependencies.py
"""
from fastapi import HTTPException
from typing import Optional

# 全局单例
_dispatcher: Optional['MessageDispatcher'] = None
_waypoint_manager: Optional['WaypointManager'] = None
_telemetry_module: Optional['TelemetryModule'] = None
_drone_nest_module: Optional['DroneNestModule'] = None
_flight_control: Optional['FlightControl'] = None
_mode_control: Optional['ModeControl'] = None
_rtk_module: Optional['RTKModule'] = None
_gimbal_control: Optional['GimbalControl'] = None  # ⭐ 新增


def set_dispatcher(dispatcher):
    """设置全局dispatcher"""
    global _dispatcher
    _dispatcher = dispatcher


def set_waypoint_manager(module):
    """设置航点管理模块"""
    global _waypoint_manager
    _waypoint_manager = module
    print(f"[Dependencies] ✅ 设置航点管理模块: {module is not None}")


def set_telemetry_module(module):
    """设置遥测模块"""
    global _telemetry_module
    _telemetry_module = module
    print(f"[Dependencies] ✅ 设置遥测模块: {module is not None}")


def set_drone_nest_module(module):
    """设置机巢模块"""
    global _drone_nest_module
    _drone_nest_module = module
    print(f"[Dependencies] ✅ 设置机巢模块: {module is not None}")


def set_mode_control(module):
    """设置模式控制模块"""
    global _mode_control
    _mode_control = module
    print(f"[Dependencies] ✅ 设置模式控制模块: {module is not None}")


def set_flight_control(module):
    """设置飞行控制模块"""
    global _flight_control
    _flight_control = module
    print(f"[Dependencies] ✅ 设置飞行控制模块: {module is not None}")


def set_rtk_module(module):
    """设置RTK模块"""
    global _rtk_module
    _rtk_module = module
    print(f"[Dependencies] ✅ 设置RTK模块: {module is not None}")


def set_gimbal_control(module):  # ⭐ 新增
    """设置云台控制模块"""
    global _gimbal_control
    _gimbal_control = module
    print(f"[Dependencies] ✅ 设置云台控制模块: {module is not None}")


def get_dispatcher():
    """获取dispatcher依赖"""
    if _dispatcher is None:
        raise HTTPException(status_code=503, detail="服务未初始化")
    return _dispatcher


def get_waypoint_manager():
    """获取waypoint_manager依赖"""
    if _waypoint_manager is None:
        raise HTTPException(status_code=400, detail="未连接到MAVLink设备")
    return _waypoint_manager


def get_telemetry_module():
    """获取telemetry_module依赖"""
    if _telemetry_module is None:
        raise HTTPException(status_code=503, detail="遥测模块未初始化")
    return _telemetry_module


def get_drone_nest_module():
    """获取drone_nest_module依赖"""
    if _drone_nest_module is None:
        raise HTTPException(status_code=503, detail="机巢遥测模块未初始化")
    return _drone_nest_module


def get_flight_control():
    """获取flight_control依赖"""
    if _flight_control is None:
        raise HTTPException(status_code=503, detail="飞行控制模块未初始化")
    return _flight_control


def get_mode_control():
    """获取mode_control依赖"""
    if _mode_control is None:
        raise HTTPException(status_code=503, detail="模式管理模块未初始化")
    return _mode_control


def get_rtk_module():
    """获取rtk_module依赖"""
    if _rtk_module is None:
        raise HTTPException(status_code=503, detail="RTK模块未初始化")
    return _rtk_module


def get_gimbal_control():  # ⭐ 新增
    """获取gimbal_control依赖"""
    if _gimbal_control is None:
        raise HTTPException(status_code=503, detail="云台控制模块未初始化")
    return _gimbal_control


def get_gimbal_control_optional():  # ⭐ 新增（可选版本，不抛异常）
    """获取gimbal_control（可能为None）"""
    return _gimbal_control


def require_connection():
    """要求已连接"""
    dispatcher = get_dispatcher()
    if not dispatcher.connection.is_connected():
        raise HTTPException(status_code=400, detail="未连接到MAVLink设备")
    return dispatcher
