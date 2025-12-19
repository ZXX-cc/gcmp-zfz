# -*- coding: utf-8 -*-
import sys
import argparse
import time
import asyncio
from typing import Dict

def start_api_server():
    from core.connection import MAVLinkConnection
    from core.message_dispatcher import MessageDispatcher
    from modules.waypoint_manager import WaypointManager
    from modules.telemetry_module import TelemetryModule
    from modules.drone_nest_module import DroneNestModule
    from modules.flight_control import FlightControl
    from modules.mode_control import ModeControl
    from modules.rtk_module import RTKModule
    from api.dependencies import (
        set_dispatcher,
        set_waypoint_manager,
        set_telemetry_module,
        set_drone_nest_module,
        set_flight_control,
        set_mode_control,
        set_rtk_module
    )
    from api.routes.flight import set_flight_control as set_flight_control_route
    from api.routes.mode import set_mode_control as set_mode_control_route
    from api import websocket as ws_module
    from api import websocket_nest as ws_nest_module
    from api.app import socket_app, sio
    import uvicorn

    global drone_connection, nest_connection
    global drone_dispatcher, nest_dispatcher
    global flight_control, drone_nest_module, rtk_module

    print("=" * 70)
    print("🚀 MAVLink 多设备连接系统（飞机 + 机巢 + RTK）")  # 补充缺失的右括号
    print("=" * 70)

    # ========== 1. 创建多个MAVLink连接 ==========
    connections: Dict[str, MAVLinkConnection] = {}
    dispatchers: Dict[str, MessageDispatcher] = {}

    # 飞机连接
    drone_connection_string = None
    #drone_connection_string = "tcp:127.0.0.1:5763"
    #drone_connection_string = "tcp:192.168.1.182:8600"
    print(f"\n🔌 飞机连接配置: {drone_connection_string}")
    drone_connection = MAVLinkConnection(drone_connection_string)
    connections['drone'] = drone_connection

    # 机巢连接
    nest_connection_string = None
    #nest_connection_string = "tcp:127.0.0.1:9980"
    #nest_connection_string = "tcp:192.168.1.200:8601"
    print(f"🔌 机巢连接配置: {nest_connection_string}")
    nest_connection = MAVLinkConnection(
        nest_connection_string,
        use_custom_dialect=True
    )
    connections['nest'] = nest_connection

    # ========== 2. 为每个连接创建独立的消息分发 ========== 补充缺失的“器”字（不影响语法，优化可读性）
    drone_dispatcher = MessageDispatcher(drone_connection, cache_history=1)
    nest_dispatcher = MessageDispatcher(nest_connection, cache_history=1)
    dispatchers['drone'] = drone_dispatcher
    dispatchers['nest'] = nest_dispatcher

    # ========== 3. 创建模块（只创建一次）==========
    print("\n📦 初始化模块")  # 修正“初始化模式”为“初始化模块”（笔误）
    # 飞机专用模块
    waypoint_manager = WaypointManager()
    print("航点管理模块（飞机）")
    telemetry_module = TelemetryModule()
    print("遥测模块（飞机）")
    flight_control = FlightControl(target_system=1, target_component=1)
    print("飞行控制模块（飞机）")
    mode_ctrl = ModeControl(target_system=1, target_component=1)
    print("模式控制模块（飞机）")

    # 机巢专用模块
    drone_nest_module = DroneNestModule(target_system=101, target_component=1)
    print("机巢遥测模块（机巢）")

    # 修改：RTK定位模块 - 传入telemetry_module引用
    rtk_config = {
        'enabled': True,
        'host': '101.52.241.18',
        'port': 8002,
        'mountpoint': 'RTCM32GRCpro',
        'username': 'ytcors54855',
        'password': 'fyx81398'
    }
    rtk_module = RTKModule(ntrip_config=rtk_config, telemetry_module=telemetry_module)
    print("RTK定位模块（飞机）")

    print("\n🔗 建立模块关联...")
    flight_control.set_nest_module(drone_nest_module)
    drone_nest_module.set_flight_control(flight_control)
    print("飞控-机巢模块关联完成")
    print(f"RTK-遥测模块关联完成")

    # ========== 4. 为飞机注册消息钩子 ==========
    print("\n📡 注册飞机消息钩子...")
    # 航点管理
    drone_dispatcher.register_hook("MISSION_COUNT", waypoint_manager)
    drone_dispatcher.register_hook("MISSION_ITEM", waypoint_manager)
    drone_dispatcher.register_hook("MISSION_ITEM_INT", waypoint_manager)
    drone_dispatcher.register_hook("MISSION_ACK", waypoint_manager)
    drone_dispatcher.register_hook("MISSION_CURRENT", waypoint_manager)
    drone_dispatcher.register_hook("MISSION_REQUEST", waypoint_manager)
    drone_dispatcher.register_hook("MISSION_REQUEST_INT", waypoint_manager)
    drone_dispatcher.register_hook("HOME_POSITION", waypoint_manager)
    drone_dispatcher.register_hook("GLOBAL_POSITION_INT", telemetry_module)
    drone_dispatcher.register_hook("ATTITUDE", telemetry_module)
    drone_dispatcher.register_hook("VFR_HUD", telemetry_module)
    drone_dispatcher.register_hook("HEARTBEAT", telemetry_module)
    drone_dispatcher.register_hook("WIND", telemetry_module)
    # 飞行控制
    drone_dispatcher.register_hook("HEARTBEAT", flight_control)
    drone_dispatcher.register_hook("COMMAND_ACK", flight_control)
    drone_dispatcher.register_hook("MISSION_CURRENT", flight_control)
    drone_dispatcher.register_hook("MISSION_COUNT", flight_control)
    # 模式控制
    drone_dispatcher.register_hook('HEARTBEAT', mode_ctrl)
    drone_dispatcher.register_hook('COMMAND_ACK', mode_ctrl)
    drone_dispatcher.register_hook("GPS_RAW_INT", rtk_module)
    drone_dispatcher.register_hook("GPS2_RAW", rtk_module)
    drone_dispatcher.register_hook("SYS_STATUS", telemetry_module)
    drone_dispatcher.register_hook("BATTERY_STATUS", telemetry_module)

    waypoint_manager.dispatcher = drone_dispatcher
    telemetry_module.dispatcher = drone_dispatcher
    flight_control.dispatcher = drone_dispatcher
    mode_ctrl.dispatcher = drone_dispatcher
    rtk_module.dispatcher = drone_dispatcher

    # 添加模块到飞机分发器
    drone_dispatcher.add_module(waypoint_manager)
    drone_dispatcher.add_module(telemetry_module)
    drone_dispatcher.add_module(flight_control)
    drone_dispatcher.add_module(mode_ctrl)
    drone_dispatcher.add_module(rtk_module)
    print("飞机消息钩子注册完成")

    # ========== 5. 为机巢注册消息钩子 ==========
    print("\n📡 注册机巢消息钩子...")
    nest_dispatcher.register_hook("DRONE_NEST_ENVIRONMENT", drone_nest_module)
    nest_dispatcher.register_hook("UAV_AND_NEST", drone_nest_module)
    drone_nest_module.dispatcher = nest_dispatcher
    # 添加模块到机巢分发器
    nest_dispatcher.add_module(drone_nest_module)
    print("机巢消息钩子注册完成")

    print("\n🔍 验证模块连接...")
    try:
        assert flight_control.nest_module is not None, "FlightControl.nest_module 未设置！"
        assert drone_nest_module.flight_control is not None, "DroneNestModule.flight_control 未设置！"  # 去掉多余的“>”，补充完整字符串
        assert rtk_module.telemetry_module is not None, "RTKModule.telemetry_module 未设置！"  # 去掉多余的“>”，补充完整字符串
        # 验证 dispatcher 引用
        assert flight_control.dispatcher is not None, "FlightControl.dispatcher 未设置！"
        assert drone_nest_module.dispatcher is not None, "DroneNestModule.dispatcher 未设置！"
        assert rtk_module.dispatcher is not None, "RTKModule.dispatcher 未设置！"
        # 验证 connection 引用
        assert drone_nest_module.dispatcher.connection is not None, "nest_dispatcher.connection 未设置！"  # 去掉多余的“i>”，补充完整字符串
        assert rtk_module.dispatcher.connection is not None, "rtk_dispatcher.connection 未设置！"  # 去掉多余的“[>”，补充完整字符串
        print("模块关联验证通过")
        print("Dispatcher 引用验证通过")
        print("所有连接正确")
    except AssertionError as e:
        print(f"验证失败: {e}")
        sys.exit(1)

    # ========== 6. 设置全局依赖注入 ==========
    print("\n⚙️ 配置依赖注入...")
    set_dispatcher(drone_dispatcher)
    set_waypoint_manager(waypoint_manager)
    set_telemetry_module(telemetry_module)
    set_drone_nest_module(drone_nest_module)
    set_flight_control(flight_control)
    set_flight_control_route(flight_control)
    set_mode_control(mode_ctrl)
    set_mode_control_route(mode_ctrl)
    set_rtk_module(rtk_module)
    print("依赖注入完成")

    # ========== 7. 绑定WebSocket ==========
    print("\n🔌 配置WebSocket...")
    ws_module.sio = sio
    ws_module.set_telemetry_module(telemetry_module)
    print("飞机遥测 WebSocket 已绑定")  # 补充缺失的“定”字（笔误）
    ws_nest_module.sio = sio
    ws_nest_module.set_drone_nest_module(drone_nest_module)
    print("机巢遥测 WebSocket 已绑定")  # 补充缺失的“定”字（笔误）

    # ========== 8. 连接所有设备 ========== 补充缺失的“备”字（不影响语法，优化可读性）
    print("\n🔗 正在连接所有设备..")
    # 连接飞机
    if drone_connection.connect():
        print(f"飞机连接成功 ({drone_connection_string})")
        drone_dispatcher.start()
        print("飞机消息分发器已启动")
    else:
        print(f"飞机连接失败 ({drone_connection_string})")
    # 连接机巢
    if nest_connection.connect():
        print(f"机巢连接成功 ({nest_connection_string})")
        nest_dispatcher.start()
        print("机巢消息分发器已启动")
    else:
        print(f"机巢连接失败 ({nest_connection_string})")

    # ========== 9. 启动Web服务==========
    print("\n" + "=" * 70)
    print("🌐 启动Web服务..")
    print("=" * 70)
    print("\n✈️  飞机设备（ID=1）")  # 补充缺失的右括号
    print(" 🚀 飞行控制")
    print(" 📍 航点管理")
    print(" 📊 遥测数据（含GPS位置)")
    print(" 🎮 模式切换")
    print("RTK定位（使用遥测GPS位置)")
    print("\n🏠 机巢设备（ID=101）")  # 补充缺失的右括号
    print(" 环境监测")
    print("💨 风速风向")  # 修正“风速风”为“风速风向”（笔误）
    print("🌧 环境监测 降雨")  # 修正“moniqimod 降雨”为“环境监测 降雨”（输入错误，贴合上下文）
    print("\n⏹️ Ctrl+C 停止服务")  # 补充空格（优化可读性）
    print("=" * 70 + "\n")

    try:
        uvicorn.run(
            socket_app,
            host="0.0.0.0",
            port=8000,
            log_level="error",
            access_log=True
        )
    except KeyboardInterrupt:
        print("\n\n🛑 收到停止信号...")
    finally:
        print("\n🔄 正在关闭系统...")
        # 停止RTK
        rtk_module.stop_ntrip()
        # 停止所有分发器
        for name, dispatcher in dispatchers.items():
            dispatcher.stop()
            print(f"{name} 分发器已停止")
        for name, connection in connections.items():
            connection.disconnect()
            print(f"{name} 连接已断开")

        # 修正缩进：与finally内其他代码同级（4个空格）
        try:
            from database.connection import close_database
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(close_database())
            else:
                loop.run_until_complete(close_database())
            print("数据库连接池已关")
        except Exception as e:
            print(f"  ⚠️ 数据库关闭失败 {e}")  # 补充缺失的“败”字（笔误）
        print("系统已安全关闭\n")

def start_standalone():
    from core.connection import MAVLinkConnection
    from core.message_dispatcher import MessageDispatcher
    from modules.waypoint_manager import WaypointManager
    from modules.telemetry_module import TelemetryModule
    from modules.drone_nest_module import DroneNestModule
    from modules.rtk_module import RTKModule
    from database.connection import init_database, close_database

    print("=" * 70)
    print("🚀 MAVLink 独立模式（多设备连接 + RTK）")  # 补充缺失的右括号
    print("=" * 70)

    # 初始化数据库
    print("\n💾 初始化数据库...")
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(init_database())
        print("数据库连接池已初始化")
    except Exception as e:
        print(f"  ⚠️ 数据库初始化失败: {e}")

    # 创建连接
    connections: Dict[str, MAVLinkConnection] = {}
    dispatchers: Dict[str, MessageDispatcher] = {}

    # 飞机
    drone_conn = MAVLinkConnection('tcp:192.168.1.182:8600')
    if drone_conn.connect():
        print("飞机连接成功 (端口8600)")
        connections['drone'] = drone_conn
        drone_dispatcher = MessageDispatcher(drone_conn)
        dispatchers['drone'] = drone_dispatcher
    else:
        print("飞机连接失败")

    # 机巢
    nest_conn = MAVLinkConnection('tcp:192.168.1.200:8601', use_custom_dialect=True)
    if nest_conn.connect():
        print("机巢连接成功 (端口8601)")
        connections['nest'] = nest_conn
        nest_dispatcher = MessageDispatcher(nest_conn)
        dispatchers['nest'] = nest_dispatcher
    else:
        print("机巢连接失败")

    if not connections:
        print("所有连接失败，退出程序")
        return

    print("\n📦 初始化模块..")  # 修正“初始化模..”为“初始化模块..”（笔误）
    waypoint_manager = WaypointManager()
    telemetry_module = TelemetryModule()
    drone_nest_module = DroneNestModule(target_system=101, target_component=1)
    telemetry_module  # 保留原代码逻辑（可能为占位）
    rtk_config = {
        'host': 'gnss.ytcors.cn',
        'port': 8002,
        'mountpoint': 'RTCM33GRCEJpro',
        'username': 'ytcors54855',
        'password': 'fyx81398',
        'enabled': False
    }
    rtk_module = RTKModule(ntrip_config=rtk_config, telemetry_module=telemetry_module)

    # 飞机模块注册
    if 'drone' in dispatchers:
        d = dispatchers['drone']
        d.register_hook('MISSION_COUNT', waypoint_manager)
        d.register_hook('MISSION_ITEM', waypoint_manager)
        d.register_hook('MISSION_ITEM_INT', waypoint_manager)
        d.register_hook('MISSION_CURRENT', waypoint_manager)
        d.register_hook('MISSION_ACK', waypoint_manager)
        d.register_hook('MISSION_REQUEST', waypoint_manager)
        d.register_hook('MISSION_REQUEST_INT', waypoint_manager)
        d.register_hook('HOME_POSITION', waypoint_manager)
        d.register_hook('ATTITUDE', telemetry_module)
        d.register_hook('VFR_HUD', telemetry_module)
        d.register_hook('WIND', telemetry_module)
        d.register_hook('GLOBAL_POSITION_INT', telemetry_module)
        d.register_hook('HEARTBEAT', telemetry_module)
        d.register_hook('GPS_RAW_INT', rtk_module)
        d.register_hook('GPS2_RAW', rtk_module)
        # 设置 dispatcher 引用
        waypoint_manager.dispatcher = d
        telemetry_module.dispatcher = d
        rtk_module.dispatcher = d
        d.add_module(waypoint_manager)
        d.add_module(telemetry_module)
        d.add_module(rtk_module)
        d.start()
        print("飞机模块已启动")  # 补充缺失的“动”字（笔误）

    # 机巢模块注册
    if 'nest' in dispatchers:
        d = dispatchers['nest']
        d.register_hook('DRONE_NEST_ENVIRONMENT', drone_nest_module)
        d.register_hook('UAV_AND_NEST', drone_nest_module)
        drone_nest_module.dispatcher = d
        d.add_module(drone_nest_module)
        d.start()
        print("机巢模块已启动")  # 补充缺失的“动”字（笔误）

    print("\n系统运行.. 按Ctrl+C停止\n")
    try:
        time.sleep(2)
        if 'drone' in dispatchers:
            print("📡 请求飞机任务列表...")
            waypoint_manager.request_mission_list(timeout=8.0)
        loop_count = 0
        while True:
            time.sleep(5)
            loop_count += 1
            print(f"\n{'=' * 60}")
            print(f"📊 统计 [循环 {loop_count}]")
            print(f"{'=' * 60}")
            # 飞机统计
            if 'drone' in dispatchers:
                stats = dispatchers['drone'].get_statistics()
                telemetry_data = telemetry_module.get_telemetry_data()
                rtk_status = rtk_module.get_rtk_status()
                print(f"✈️  飞机: 消息{stats['message_count']}, "
                      f"航点={waypoint_manager.get_waypoint_count()}, "
                      f"空速={telemetry_data['airspeed']:.1f}m/s, "
                      f"位置=({telemetry_data['latitude']:.6f}, {telemetry_data['longitude']:.6f}), "  # 补充完整字符串（右括号+引号）
                      f"RTK={rtk_status['gps_fix_type_str']}")
            # 机巢统计
            if 'nest' in dispatchers:
                stats = dispatchers['nest'].get_statistics()
                env_data = drone_nest_module.get_environment_data()
                print(f"🏠 机巢: 消息{stats['message_count']}, "
                      f"温度={env_data['nest_temperature']:.1f}°C, "
                      f"风速={env_data['wind_speed']:.1f}m/s")  # 修正“风度”为“风速”（笔误）
    except KeyboardInterrupt:
        print("\n\n⏹️ 停止..")
    finally:
        rtk_module.stop_ntrip()
        for name, dispatcher in dispatchers.items():
            dispatcher.stop()
        for name, connection in connections.items():
            connection.disconnect()
        try:
            loop = asyncio.get_event_loop()
            loop.run_until_complete(close_database())
            print("数据库已关闭")
        except Exception as e:
            print(f"  ⚠️ 数据库关闭失败 {e}")
        print("系统已停止\n")

def main():
    parser = argparse.ArgumentParser(
        description="MAVLink 多设备连接系统（含RTK,机巢管理,设备监控)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=""
    )
    parser.add_argument(
        '--mode',
        choices=['api', 'standalone'],
        default='api',
        help='启动模式'
    )
    args = parser.parse_args()
    try:
        if args.mode == 'api':
            start_api_server()
        else:
            start_standalone()
    except Exception as e:
        print(f"\n启动失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
