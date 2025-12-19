"""
机巢遥测数据路由
api/routes/nest_telemetry.py
"""
from fastapi import APIRouter, HTTPException, Query, Body
from typing import Dict, Any, List
from pydantic import BaseModel

from api.models.responses import (
    APIResponse,
    NestEnvironmentResponse,
    NestStatusResponse,
    WeatherSummaryResponse,
    FlightSuitabilityResponse,
    NestStatisticsResponse
)
from api.dependencies import get_drone_nest_module
from generated_dialect.gcs_order_protocol import GCSCommand, DoorState

router = APIRouter(prefix="/api/nest", tags=["Nest Telemetry"])


# ========== Pydantic 模型定义 ==========

class GCSCommandRequest(BaseModel):
    """地面站命令请求模型"""
    commands: List[str]  # GCSCommand 名称列表，例如 ["TAKEOFF_OPEN", "MANUAL_CHARGE"]
    nest_temperature: float = 0.0
    wind_direction: float = 0.0
    wind_speed: float = 0.0
    atmospheric_pressure: float = 0.0
    rainfall: float = 0.0
    ac_temp: int = 0


# ========== 环境数据接口 ==========

@router.get("/environment", response_model=NestEnvironmentResponse)
async def get_nest_environment():
    """
    获取机巢环境监测数据

    返回：
    - 机巢温度
    - 风向风速
    - 大气压力
    - 降雨量
    - 空调温度
    - 地面站指令（原始值）
    - ⭐ 地面站指令（解码后）
    """
    nest_module = get_drone_nest_module()
    env_data = nest_module.get_environment_data()

    # ⭐ 将解码后的 gcs_order 对象转换为字典（如果存在）
    if env_data.get("gcs_order_decoded"):
        decoded = env_data["gcs_order_decoded"]
        env_data["gcs_order_decoded"] = {
            "raw_value": decoded.raw_value,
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

    return env_data


@router.get("/wind")
async def get_wind_info():
    """
    获取风力信息

    返回风向和风速数据
    """
    nest_module = get_drone_nest_module()
    return nest_module.get_wind_info()


@router.get("/weather", response_model=WeatherSummaryResponse)
async def get_weather_summary():
    """
    获取天气概况

    返回温度、气压、降雨、风速等天气数据摘要
    """
    nest_module = get_drone_nest_module()
    return nest_module.get_weather_summary()


# ========== 状态数据接口 ==========

@router.get("/status", response_model=NestStatusResponse)
async def get_nest_status():
    """
    获取无人机-机巢状态

    返回：
    - 相对地面高度
    - 状态标志位
    """
    nest_module = get_drone_nest_module()
    return nest_module.get_uav_nest_status()


@router.get("/status/decoded")
async def get_decoded_status(
        status: int = Query(None, description="状态值（留空使用当前状态）")
):
    """
    获取解码后的状态标志

    将状态位解析为具体的状态信息
    """
    nest_module = get_drone_nest_module()
    return nest_module.decode_status_flags(status)


# ========== ⭐ gcs_order 协议接口 ==========

@router.get("/gcs-order")
async def get_gcs_order():
    """
    获取当前 gcs_order 状态（原始值和解码后）

    返回：
    - raw_value: 原始 uint32_t 值
    - hex_value: 十六进制表示
    - binary_value: 二进制表示
    - decoded: 解码后的状态信息
    """
    nest_module = get_drone_nest_module()
    decoded = nest_module.get_gcs_order_decoded()

    if not decoded:
        raise HTTPException(status_code=404, detail="gcs_order 数据不可用")

    return {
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


@router.post("/gcs-order/send")
async def send_gcs_command(request: GCSCommandRequest):
    """
    ⭐ 向机巢发送地面站命令

    请求体示例：
    ```json
    {
        "commands": ["TAKEOFF_OPEN"],
        "nest_temperature": 25.5,
        "wind_direction": 180.0,
        "wind_speed": 5.2,
        "atmospheric_pressure": 101.3,
        "rainfall": 0.0,
        "ac_temp": 22
    }
    ```

    可用命令：
    - TAKEOFF_OPEN: 开盖命令（起飞命令）
    - MANUAL_OPEN: 手动开盖
    - MANUAL_CLOSE: 手动关盖
    - MANUAL_CHARGE: 手动充电
    - MANUAL_POWER_OFF: 手动下电
    - MANUAL_ESTOP: 手动急停
    - MANUAL_INIT: 手动设备初始化（归中）
    - ABORT_TAKEOFF: 手动终止起飞
    - ABORT_LANDING: 手动终止降落
    """
    nest_module = get_drone_nest_module()

    try:
        # 验证命令名称
        valid_commands = [cmd.name for cmd in GCSCommand]
        invalid_cmds = [cmd for cmd in request.commands if cmd not in valid_commands]

        if invalid_cmds:
            raise HTTPException(
                status_code=400,
                detail=f"无效的命令: {invalid_cmds}，可用命令: {valid_commands}"
            )

        # 转换命令名称为枚举
        commands = [GCSCommand[cmd_name] for cmd_name in request.commands]

        # 发送命令
        nest_module.send_gcs_command(
            *commands,
            nest_temp=request.nest_temperature,
            wind_dir=request.wind_direction,
            wind_speed=request.wind_speed,
            pressure=request.atmospheric_pressure,
            rainfall=request.rainfall,
            ac_temp=request.ac_temp
        )

        return {
            "success": True,
            "message": f"已发送命令: {request.commands}",
            "commands": request.commands
        }

    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"无效的命令: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"发送命令失败: {str(e)}")


# ⭐ 便捷命令接口（无需指定参数）
@router.post("/commands/takeoff")
async def request_takeoff():
    """请求机巢开盖并起飞"""
    nest_module = get_drone_nest_module()
    nest_module.request_takeoff()
    return {"success": True, "message": "已发送起飞命令"}


@router.post("/commands/open-door")
async def manual_open_door():
    """手动开盖"""
    nest_module = get_drone_nest_module()
    nest_module.manual_open_door()
    return {"success": True, "message": "已发送开盖命令"}


@router.post("/commands/close-door")
async def manual_close_door():
    """手动关盖"""
    nest_module = get_drone_nest_module()
    nest_module.manual_close_door()
    return {"success": True, "message": "已发送关盖命令"}


@router.post("/commands/charge")
async def start_charging():
    """启动充电"""
    nest_module = get_drone_nest_module()
    nest_module.start_charging()
    return {"success": True, "message": "已发送充电命令"}


@router.post("/commands/power-off")
async def power_off():
    """手动下电"""
    nest_module = get_drone_nest_module()
    nest_module.power_off()
    return {"success": True, "message": "已发送下电命令"}


@router.post("/commands/emergency-stop")
async def emergency_stop():
    """紧急停止"""
    nest_module = get_drone_nest_module()
    nest_module.emergency_stop()
    return {"success": True, "message": "已发送急停命令"}


@router.post("/commands/initialize")
async def initialize_device():
    """设备初始化（归中）"""
    nest_module = get_drone_nest_module()
    nest_module.initialize_device()
    return {"success": True, "message": "已发送初始化命令"}


@router.post("/commands/abort-takeoff")
async def abort_takeoff():
    """终止起飞"""
    nest_module = get_drone_nest_module()
    nest_module.abort_takeoff()
    return {"success": True, "message": "已发送终止起飞命令"}


@router.post("/commands/abort-landing")
async def abort_landing():
    """终止降落"""
    nest_module = get_drone_nest_module()
    nest_module.abort_landing()
    return {"success": True, "message": "已发送终止降落命令"}


# ========== 综合数据接口 ==========

@router.get("/all")
async def get_all_nest_data():
    """
    获取所有机巢数据

    包括环境数据、状态数据、天气概况、统计信息和 gcs_order 解码
    """
    nest_module = get_drone_nest_module()

    # 获取解码后的 gcs_order
    decoded = nest_module.get_gcs_order_decoded()
    gcs_order_info = None

    if decoded:
        gcs_order_info = {
            "raw_value": decoded.raw_value,
            "hex_value": f"0x{decoded.raw_value:08X}",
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

    return {
        "environment": nest_module.get_environment_data(),
        "status": nest_module.get_uav_nest_status(),
        "weather": nest_module.get_weather_summary(),
        "statistics": nest_module.get_statistics(),
        "gcs_order": gcs_order_info  # ⭐ 新增
    }


# ========== 适飞性评估接口 ==========

@router.get("/flight-check", response_model=FlightSuitabilityResponse)
async def check_flight_suitability(
        max_wind_speed: float = Query(10.0, description="最大允许风速 (m/s)", ge=0),
        max_rainfall: float = Query(1.0, description="最大允许降雨量 (mm/h)", ge=0)
):
    """
    判断天气是否适合飞行

    参数：
    - max_wind_speed: 最大允许风速（默认10 m/s）
    - max_rainfall: 最大允许降雨量（默认1 mm/h）

    返回适飞性评估结果
    """
    nest_module = get_drone_nest_module()
    return nest_module.is_weather_suitable_for_flight(
        max_wind_speed=max_wind_speed,
        max_rainfall=max_rainfall
    )


# ========== 统计信息接口 ==========

@router.get("/statistics", response_model=NestStatisticsResponse)
async def get_nest_statistics():
    """
    获取机巢模块统计信息

    包括：
    - 消息接收计数
    - 数据有效性
    - 回调数量
    """
    nest_module = get_drone_nest_module()
    return nest_module.get_statistics()


# ========== 数据有效性检查 ==========

@router.get("/health")
async def check_nest_health():
    """
    检查机巢数据健康状态

    返回各项数据的有效性和最后更新时间
    """
    nest_module = get_drone_nest_module()

    env_data = nest_module.get_environment_data()
    status_data = nest_module.get_uav_nest_status()

    import time
    current_time = time.time()

    return {
        "environment": {
            "valid": env_data["data_valid"],
            "last_update": env_data["last_update"],
            "age_seconds": current_time - env_data["last_update"] if env_data["last_update"] > 0 else None
        },
        "status": {
            "valid": status_data["data_valid"],
            "last_update": status_data["last_update"],
            "age_seconds": current_time - status_data["last_update"] if status_data["last_update"] > 0 else None
        },
        "overall_health": env_data["data_valid"] and status_data["data_valid"]
    }


# ========== 温度相关接口 ==========

@router.get("/temperature")
async def get_temperature_info():
    """
    获取温度相关信息

    包括机巢温度和空调温度
    """
    nest_module = get_drone_nest_module()
    env_data = nest_module.get_environment_data()

    return {
        "nest_temperature": env_data["nest_temperature"],
        "ac_temp": env_data["ac_temp"],
        "data_valid": env_data["data_valid"],
        "last_update": env_data["last_update"]
    }


# ========== 降雨量接口 ==========

@router.get("/rainfall")
async def get_rainfall_info():
    """
    获取降雨量信息
    """
    nest_module = get_drone_nest_module()
    env_data = nest_module.get_environment_data()

    return {
        "rainfall": env_data["rainfall"],
        "unit": "mm/h",
        "data_valid": env_data["data_valid"],
        "last_update": env_data["last_update"]
    }


# ========== 气压接口 ==========

@router.get("/pressure")
async def get_pressure_info():
    """
    获取大气压力信息
    """
    nest_module = get_drone_nest_module()
    env_data = nest_module.get_environment_data()

    return {
        "atmospheric_pressure": env_data["atmospheric_pressure"],
        "unit": "kPa",
        "data_valid": env_data["data_valid"],
        "last_update": env_data["last_update"]
    }
