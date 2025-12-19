"""
机巢遥测模块 - 处理机巢环境监测和无人机-机巢状态数据
modules/drone_nest_module.py
"""
import time
from typing import Optional, Dict, Any, List, Callable
from modules.base_module import BaseModule
from core.message_dispatcher import MAVLinkMessage, MessageDispatcher
from pymavlink import mavutil
import sys
import os

# 添加自定义 dialect 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dialect_path = os.path.join(project_root, 'generated_dialect')

if dialect_path not in sys.path:
    sys.path.insert(0, dialect_path)

# 导入自定义 dialect（包含你的自定义消息）
import generated_dialect.drone_nest as drone_nest
from generated_dialect.gcs_order_protocol import (
    GCSOrderCodec,
    GCSCommand,
    DoorState,
    GCSOrderDecoded  # ⭐ 新增导入
)


class DroneNestModule(BaseModule):
    """
    机巢遥测模块

    功能：
    - 实时接收机巢环境监测数据（温度、风速、气压、降雨等）
    - 接收无人机与机巢的状态数据
    - 支持数据回调推送
    - ⭐ 支持一键启航协议（转发机巢消息到FlightControl）
    - ⭐ 支持 gcs_order 位域协议解析
    - 提供数据查询接口
    """

    def __init__(self, target_system: int = 101, target_component: int = 1):
        """初始化机巢遥测模块"""
        super().__init__("DroneNestModule")
        self.target_system = target_system
        self.target_component = target_component
        self.dispatcher: Optional[MessageDispatcher] = None

        # 机巢环境数据
        self.environment_data = {
            "nest_temperature": 0.0,      # 机巢内部温度 (°C)
            "wind_direction": 0.0,        # 风向 (0-360°)
            "wind_speed": 0.0,            # 风速 (m/s)
            "atmospheric_pressure": 0.0,  # 大气压力 (kPa)
            "rainfall": 0.0,              # 降雨量 (mm/h)
            "ac_temp": 0,                 # 空调温度
            "gcs_order": 0,               # 地面站指令（原始值）
            "gcs_order_decoded": None,    # ⭐ 解码后的 gcs_order（GCSOrderDecoded对象）
            "last_update": 0.0,           # 最后更新时间
            "data_valid": False           # 数据有效性
        }

        # 无人机-机巢状态数据
        self.uav_nest_status = {
            "rel_alt": 0.0,              # 相对地面高度 (m)
            "status": 0,                 # 状态标志
            "last_update": 0.0,          # 最后更新时间
            "data_valid": False          # 数据有效性
        }

        # 数据更新回调列表
        self.env_callbacks: List[Callable] = []
        self.status_callbacks: List[Callable] = []

        # 数据统计
        self.env_message_count = 0
        self.status_message_count = 0

        # 数据超时设置（秒）
        self.data_timeout = 5.0

        # ⭐ 飞行控制模块引用（用于一键启航协议）
        self.flight_control = None

        # ⭐ gcs_order 编解码器
        self.gcs_codec = GCSOrderCodec()

        # ⭐ 上一次的 gcs_order（用于检测变化）
        self._last_gcs_order = 0
        # ⭐ 新增：记录上一次的状态（用于复位检测）
        self.last_door_state = None
        self.last_charging = None
        self.last_homing = None
        self.last_allow_takeoff = None
        self.last_estop = None

    # ========== 模块关联 ==========

    def set_flight_control(self, flight_control):
        """
        注入飞行控制模块（用于一键启航协议）

        Args:
            flight_control: FlightControl模块实例
        """
        self.flight_control = flight_control
        self.log("✅ 已关联飞行控制模块")

    # ========== 消息处理 ==========

    def on_message(self, message: MAVLinkMessage):
        """
        处理MAVLink消息

        Args:
            message: MAVLink消息对象
        """
        msg = message.msg
        msg_type = message.msg_type

        if msg_type == "DRONE_NEST_ENVIRONMENT":
            self._handle_nest_environment(msg)
        elif msg_type == "UAV_AND_NEST":
            self._handle_uav_nest_status(msg)
            self._forward_to_drone(message)

    def _forward_to_drone(self, message: MAVLinkMessage):
        """
        直接转发原始MAVLink消息给飞机

        Args:
            message: MAVLinkMessage对象（包含原始buf）
        """
        if not self.flight_control or not self.flight_control.dispatcher:
            self.log("⚠️ 无法转发消息：飞机连接未就绪", "WARNING")
            return

        try:
            # 获取飞机的连接对象
            drone_connection = self.flight_control.dispatcher.connection

            if not drone_connection or not drone_connection.is_connected():
                self.log("⚠️ 飞机未连接", "WARNING")
                return

            # ⭐ 关键：直接转发原始字节
            if hasattr(message, 'buf') and message.buf:
                drone_connection.master.write(message.buf)
                return

            # 方法2：重新打包（如果没有保存buf）
            msgbuf = message.msg.pack(drone_connection.master.mav)
            drone_connection.master.write(msgbuf)

        except Exception as e:
            self.log(f"转发消息失败: {e}", "ERROR")
            import traceback
            traceback.print_exc()

    def _handle_nest_environment(self, msg):
        """
        处理机巢环境消息（统一版本）

        功能：
        1. 更新本地数据缓存
        2. ⭐ 解析 gcs_order 位域协议
        3. ⭐ 检测 gcs_order 变化并触发事件
        4. 通知回调函数（WebSocket推送）
        5. 转发给飞行控制模块（一键启航协议）

        Args:
            msg: DRONE_NEST_ENVIRONMENT消息对象
        """
        try:
            # ⭐ 1. 解析 gcs_order（从机巢主控发送的状态）
            gcs_order_raw = int(msg.gcs_order)
            decoded_order = self.gcs_codec.decode_nest_status(gcs_order_raw)

            # ⭐ 2. 更新环境数据缓存
            self.environment_data.update({
                "nest_temperature": float(msg.nest_temperature),
                "wind_direction": float(msg.wind_direction),
                "wind_speed": float(msg.wind_speed),
                "atmospheric_pressure": float(msg.atmospheric_pressure),
                "rainfall": float(msg.rainfall),
                "ac_temp": int(msg.ac_temp),
                "gcs_order": gcs_order_raw,               # 原始值
                "gcs_order_decoded": decoded_order,       # ⭐ 解码后的对象
                "last_update": time.time(),
                "data_valid": True
            })

            # 增加消息计数
            self.env_message_count += 1

            # ⭐ 3. 检测 gcs_order 变化（仅在变化时输出日志）
            if gcs_order_raw != self._last_gcs_order:
                self.log(
                    f"📊 gcs_order 变化: 0x{self._last_gcs_order:08X} → 0x{gcs_order_raw:08X}\n"
                    f"{decoded_order}"
                )
                self._last_gcs_order = gcs_order_raw

                # ⭐ 触发关键状态处理
                self._handle_gcs_order_changes(decoded_order)

            # ⭐ 4. 定期输出环境数据（降低频率）
            if self.env_message_count % 100 == 0:
                self.log(
                    f"机巢环境 - 温度:{msg.nest_temperature:.1f}°C, "
                    f"风速:{msg.wind_speed:.1f}m/s, "
                    f"舱门:{decoded_order.door_state if decoded_order.door_state else 'N/A'}"
                )

            # ⭐ 5. 通知WebSocket回调函数
            self._notify_env_callbacks()

            # ⭐ 6. 转发给飞行控制模块（用于一键启航协议）
            if self.flight_control:
                self.flight_control.handle_nest_environment_from_callback(msg)

        except Exception as e:
            self.log(f"处理环境数据时出错: {e}", "ERROR")
            import traceback
            traceback.print_exc()

    def _handle_gcs_order_changes(self, decoded: GCSOrderDecoded):
        """
        ⭐ 处理 gcs_order 关键状态变化

        Args:
            decoded: 解码后的 GCSOrderDecoded 对象
        """
        try:
            # 检测允许起飞信号
            if decoded.allow_takeoff:
                self.log("✅ 机巢允许起飞，准备执行起飞流程")
                # TODO: 触发自动起飞逻辑
                if self.flight_control:
                    # 可以调用飞行控制模块的起飞方法
                    pass

            # 检测急停信号
            if decoded.estop:
                self.log("🚨 检测到急停信号，立即终止所有操作", "ERROR")
                # TODO: 执行急停逻辑
                if self.flight_control:
                    # 可以调用飞行控制模块的急停方法
                    pass

            # 检测舱门打开且PLC就绪
            if decoded.door_state == "打开" and decoded.plc_ready:
                self.log("🚪 舱门已打开且PLC就绪，可以起飞")

            # 检测起飞流程执行中
            if decoded.takeoff_in_progress:
                self.log("🛫 起飞流程执行中...")

            # 检测降落流程执行中
            if decoded.landing_in_progress:
                self.log("🛬 降落流程执行中...")

            # ⭐ 新增：复位条件检测
            self._check_and_send_reset(decoded)

        except Exception as e:
            self.log(f"处理 gcs_order 变化时出错: {e}", "ERROR")

    def _check_and_send_reset(self, decoded: GCSOrderDecoded):
        """
        ⭐ 检测是否需要发送复位指令

        复位条件（基于状态变化）：
        - 舱门从 "关闭" → "打开"：触发 MANUAL_OPEN 复位
        - 舱门从 "打开" → "关闭"：触发 MANUAL_CLOSE 复位
        - 充电从 False → True：触发 MANUAL_CHARGE 复位
        - 归中从 False → True：触发 MANUAL_INIT 复位
        - allow_takeoff 从 True → False（且上次有起飞流程）：触发 TAKEOFF_OPEN 复位

        Args:
            decoded: 解码后的 GCSOrderDecoded 对象
        """
        try:
            # 🔍 调试日志1: 打印当前状态
            print(f"\n{'=' * 60}")
            print(f"🔍 [复位检测] 当前状态:")
            print(f"   - 舱门状态: {decoded.door_state} (上次: {self.last_door_state})")
            print(f"   - 允许起飞: {decoded.allow_takeoff} (上次: {self.last_allow_takeoff})")
            print(f"   - 充电状态: {decoded.charging} (上次: {self.last_charging})")
            print(f"   - 急停状态: {decoded.estop} (上次: {self.last_estop})")
            print(f"   - 归中状态: {decoded.homing} (上次: {self.last_homing})")
            print(f"{'=' * 60}\n")

            should_reset = False
            reset_reason = ""

            # ⭐ 检测1：舱门打开完成（关闭 → 打开）
            if self.last_door_state == "关闭" and decoded.door_state == "打开":
                should_reset = True
                reset_reason = "舱门已打开 (MANUAL_OPEN 完成)"
                print(f"🔍 [复位检测] ✅ 检测到: {reset_reason}")

            # ⭐ 检测2：舱门关闭完成（打开 → 关闭）
            elif self.last_door_state == "打开" and decoded.door_state == "关闭":
                should_reset = True
                reset_reason = "舱门已关闭 (MANUAL_CLOSE 完成)"
                print(f"🔍 [复位检测] ✅ 检测到: {reset_reason}")

            # ⭐ 检测3：充电启动（False → True）
            elif self.last_charging == False and decoded.charging == True:
                should_reset = True
                reset_reason = "充电已启动 (MANUAL_CHARGE 完成)"
                print(f"🔍 [复位检测] ✅ 检测到: {reset_reason}")

            # ⭐ 检测4：归中完成（False → True）
            elif self.last_homing == False and decoded.homing == True:
                should_reset = True
                reset_reason = "设备已归中 (MANUAL_INIT 完成)"
                print(f"🔍 [复位检测] ✅ 检测到: {reset_reason}")

            # ⭐ 检测5：起飞流程完成（allow_takeoff: True → False）
            elif self.last_allow_takeoff == True and decoded.allow_takeoff == False:
                should_reset = True
                reset_reason = "起飞流程已完成 (TAKEOFF_OPEN 完成)"
                print(f"🔍 [复位检测] ✅ 检测到: {reset_reason}")

            # ⭐ 检测6：下电完成（estop: True → False）
            # 注意：这个逻辑可能需要根据实际情况调整
            # elif self.last_estop == True and decoded.estop == False:
            #     should_reset = True
            #     reset_reason = "下电完成 (MANUAL_POWER_OFF 完成)"
            #     print(f"🔍 [复位检测] ✅ 检测到: {reset_reason}")

            # 🔍 调试日志2: 打印复位决策结果
            print(f"\n{'=' * 60}")
            print(f"🔍 [复位决策] 是否需要复位: {should_reset}")
            if should_reset:
                print(f"🔍 [复位决策] 复位原因: {reset_reason}")
            print(f"{'=' * 60}\n")

            # 发送复位指令
            if should_reset:
                self.log(f"🔄 触发复位: {reset_reason}")
                self._send_reset_command()

            # ⭐ 更新状态记录
            self.last_door_state = decoded.door_state
            self.last_charging = decoded.charging
            self.last_homing = decoded.homing
            self.last_allow_takeoff = decoded.allow_takeoff
            self.last_estop = decoded.estop

        except Exception as e:
            self.log(f"检测复位条件时出错: {e}", "ERROR")
            import traceback
            traceback.print_exc()

    def _send_reset_command(self):
        """
        ⭐ 发送复位指令

        复位指令定义:除位0(PROTOCOL_VALID)为1外,其他位全为0
        即 gcs_order = 0x00000001
        """
        try:
            # 🔍 调试日志1: 进入发送流程
            print(f"\n{'=' * 60}")
            print(f"🔍 [发送复位] 开始构造复位指令...")

            # 方法1: 使用 encode_gcs_command(不传入任何命令)
            # 会自动生成 0x00000001
            reset_order = self.gcs_codec.encode_gcs_command()

            # 🔍 调试日志2: 打印复位指令值
            print(f"🔍 [发送复位] 复位指令值: 0x{reset_order:08X} (二进制: {reset_order:032b})")

            # 发送复位消息
            if not self.dispatcher or not self.dispatcher.connection:
                print(f"🔍 [发送复位] ❌ 机巢连接未就绪")
                self.log("⚠️ 无法发送复位指令:机巢连接未就绪", "WARNING")
                return

            connection = self.dispatcher.connection
            print(f"🔍 [发送复位] 获取到连接对象: {type(connection)}")

            mav_obj = (connection.mav if hasattr(connection, 'mav')
                       else connection.master.mav if hasattr(connection, 'master')
            else None)

            if not mav_obj:
                print(f"🔍 [发送复位] ❌ 无法找到 MAV 对象")
                self.log("⚠️ 无法找到 MAV 对象", "ERROR")
                return

            print(f"🔍 [发送复位] 获取到 MAV 对象: {type(mav_obj)}")

            # 构造并发送消息(复用环境数据)
            if hasattr(mav_obj, 'drone_nest_environment_send'):
                print(f"🔍 [发送复位] 使用便捷方法发送...")
                mav_obj.drone_nest_environment_send(
                    gcs_order=int(reset_order),
                    nest_temperature=float(self.environment_data.get("nest_temperature", 0.0)),
                    wind_direction=float(self.environment_data.get("wind_direction", 0.0)),
                    wind_speed=float(self.environment_data.get("wind_speed", 0.0)),
                    atmospheric_pressure=float(self.environment_data.get("atmospheric_pressure", 0.0)),
                    rainfall=float(self.environment_data.get("rainfall", 0.0)),
                    ac_temp=int(self.environment_data.get("ac_temp", 0))
                )
                print(f"🔍 [发送复位] ✅ 便捷方法发送成功")
            else:
                print(f"🔍 [发送复位] 使用手动打包方法...")
                # 手动打包
                response_msg = drone_nest.MAVLink_drone_nest_environment_message(
                    gcs_order=int(reset_order),
                    nest_temperature=float(self.environment_data.get("nest_temperature", 0.0)),
                    wind_direction=float(self.environment_data.get("wind_direction", 0.0)),
                    wind_speed=float(self.environment_data.get("wind_speed", 0.0)),
                    atmospheric_pressure=float(self.environment_data.get("atmospheric_pressure", 0.0)),
                    rainfall=float(self.environment_data.get("rainfall", 0.0)),
                    ac_temp=int(self.environment_data.get("ac_temp", 0))
                )
                msgbuf = response_msg.pack(mav_obj)
                print(f"🔍 [发送复位] 消息打包完成,长度: {len(msgbuf)} 字节")

                if hasattr(connection, 'master'):
                    connection.master.write(msgbuf)
                    print(f"🔍 [发送复位] ✅ 通过 connection.master.write 发送成功")
                elif hasattr(connection, 'write'):
                    connection.write(msgbuf)
                    print(f"🔍 [发送复位] ✅ 通过 connection.write 发送成功")

            self.log(f"✅ 已发送复位指令: gcs_order=0x{reset_order:08X}")
            print(f"🔍 [发送复位] ✅ 复位指令已成功发送到机巢")
            print(f"{'=' * 60}\n")

        except Exception as e:
            print(f"🔍 [发送复位] ❌ 发送失败: {e}")
            self.log(f"发送复位指令失败: {e}", "ERROR")
            import traceback
            traceback.print_exc()

    def _handle_uav_nest_status(self, msg):
        """
        处理无人机-机巢状态数据

        Args:
            msg: UAV_AND_NEST消息
        """
        try:
            self.uav_nest_status.update({
                "rel_alt": float(msg.rel_alt),
                "status": int(msg.status),
                "last_update": time.time(),
                "data_valid": True
            })

            self.status_message_count += 1

            # 通知回调
            self._notify_status_callbacks()

        except Exception as e:
            self.log(f"处理状态数据时出错: {e}", "ERROR")

    # ========== 一键启航协议支持 ==========

    def send_gcs_command(self, *commands: GCSCommand,
                        nest_temp: float = 0.0,
                        wind_dir: float = 0.0,
                        wind_speed: float = 0.0,
                        pressure: float = 0.0,
                        rainfall: float = 0.0,
                        ac_temp: int = 0):
        """
        ⭐ 向机巢发送地面站命令（新增方法）

        Args:
            *commands: GCSCommand 枚举值（可变参数）
            nest_temp: 机巢温度（可选，默认0.0）
            wind_dir: 风向（可选）
            wind_speed: 风速（可选）
            pressure: 气压（可选）
            rainfall: 降雨量（可选）
            ac_temp: 空调温度（可选）

        Example:
            >>> # 发送开盖命令
            >>> self.send_gcs_command(GCSCommand.TAKEOFF_OPEN)
            >>>
            >>> # 发送多个命令
            >>> self.send_gcs_command(
            ...     GCSCommand.MANUAL_OPEN,
            ...     GCSCommand.MANUAL_CHARGE
            ... )
        """
        if not self.dispatcher or not self.dispatcher.connection:
            self.log("⚠️ 机巢连接未就绪，无法发送命令", "WARNING")
            return

        try:
            # ⭐ 编码命令
            gcs_order = self.gcs_codec.encode_gcs_command(*commands)

            # 构造消息
            connection = self.dispatcher.connection

            if hasattr(connection, 'mav'):
                mav_obj = connection.mav
            elif hasattr(connection, 'master') and hasattr(connection.master, 'mav'):
                mav_obj = connection.master.mav
            else:
                self.log("⚠️ 无法找到 MAV 对象", "ERROR")
                return

            # 使用便捷方法（如果存在）
            if hasattr(mav_obj, 'drone_nest_environment_send'):
                mav_obj.drone_nest_environment_send(
                    gcs_order=int(gcs_order),
                    nest_temperature=float(nest_temp),
                    wind_direction=float(wind_dir),
                    wind_speed=float(wind_speed),
                    atmospheric_pressure=float(pressure),
                    rainfall=float(rainfall),
                    ac_temp=int(ac_temp)
                )
                self.log(
                    f"📤 已发送命令: {[cmd.name for cmd in commands]}, "
                    f"gcs_order=0x{gcs_order:08X}"
                )
                return

            # 手动构造消息
            response_msg = drone_nest.MAVLink_drone_nest_environment_message(
                gcs_order=int(gcs_order),
                nest_temperature=float(nest_temp),
                wind_direction=float(wind_dir),
                wind_speed=float(wind_speed),
                atmospheric_pressure=float(pressure),
                rainfall=float(rainfall),
                ac_temp=int(ac_temp)
            )

            msgbuf = response_msg.pack(mav_obj)

            if hasattr(connection, 'master'):
                connection.master.write(msgbuf)
            elif hasattr(connection, 'write'):
                connection.write(msgbuf)
            else:
                self.log("⚠️ 无法找到写入方法", "ERROR")
                return

            self.log(
                f"📤 已发送命令: {[cmd.name for cmd in commands]}, "
                f"gcs_order=0x{gcs_order:08X}"
            )

        except Exception as e:
            self.log(f"发送命令失败: {e}", "ERROR")
            import traceback
            traceback.print_exc()

    def send_gcs_order_response(self, gcs_order: int, original_msg):
        """
        ⭐ 向机巢发送协议响应消息（保留兼容旧版本）

        由 FlightControl 调用，用于回复机巢的协议消息

        Args:
            gcs_order: 要设置的gcs_order值
            original_msg: 原始机巢消息（复制环境数据）
        """
        if not self.dispatcher or not self.dispatcher.connection:
            self.log("⚠️ 机巢连接未就绪，无法发送响应", "WARNING")
            return

        try:
            connection = self.dispatcher.connection

            if hasattr(connection, 'mav'):
                mav_obj = connection.mav
            elif hasattr(connection, 'master') and hasattr(connection.master, 'mav'):
                mav_obj = connection.master.mav
            else:
                self.log("⚠️ 无法找到 MAV 对象", "ERROR")
                return

            if hasattr(mav_obj, 'drone_nest_environment_send'):
                mav_obj.drone_nest_environment_send(
                    gcs_order=int(gcs_order),
                    nest_temperature=float(original_msg.nest_temperature),
                    wind_direction=float(original_msg.wind_direction),
                    wind_speed=float(original_msg.wind_speed),
                    atmospheric_pressure=float(original_msg.atmospheric_pressure),
                    rainfall=float(original_msg.rainfall),
                    ac_temp=int(original_msg.ac_temp)
                )
                self.log(f"📤 已向机巢发送 gcs_order=0x{gcs_order:08X}")
                return

            response_msg = drone_nest.MAVLink_drone_nest_environment_message(
                gcs_order=int(gcs_order),
                nest_temperature=float(original_msg.nest_temperature),
                wind_direction=float(original_msg.wind_direction),
                wind_speed=float(original_msg.wind_speed),
                atmospheric_pressure=float(original_msg.atmospheric_pressure),
                rainfall=float(original_msg.rainfall),
                ac_temp=int(original_msg.ac_temp)
            )

            msgbuf = response_msg.pack(mav_obj)

            if hasattr(connection, 'master'):
                connection.master.write(msgbuf)
            elif hasattr(connection, 'write'):
                connection.write(msgbuf)
            else:
                self.log("⚠️ 无法找到写入方法", "ERROR")
                return

            self.log(f"📤 已向机巢发送 gcs_order=0x{gcs_order:08X}")

        except Exception as e:
            self.log(f"发送响应消息失败: {e}", "ERROR")
            import traceback
            traceback.print_exc()

    # ⭐ 便捷命令方法
    def request_takeoff(self):
        """请求机巢开盖并起飞"""
        self.send_gcs_command(GCSCommand.TAKEOFF_OPEN)

    def manual_open_door(self):
        """手动开盖"""
        self.send_gcs_command(GCSCommand.MANUAL_OPEN)

    def manual_close_door(self):
        """手动关盖"""
        self.send_gcs_command(GCSCommand.MANUAL_CLOSE)

    def start_charging(self):
        """启动充电"""
        self.send_gcs_command(GCSCommand.MANUAL_CHARGE)

    def power_off(self):
        """手动下电"""
        self.send_gcs_command(GCSCommand.MANUAL_POWER_OFF)

    def emergency_stop(self):
        """紧急停止"""
        self.send_gcs_command(GCSCommand.MANUAL_ESTOP)

    def initialize_device(self):
        """设备初始化（归中）"""
        self.send_gcs_command(GCSCommand.MANUAL_INIT)

    def abort_takeoff(self):
        """终止起飞"""
        self.send_gcs_command(GCSCommand.ABORT_TAKEOFF)

    def abort_landing(self):
        """终止降落"""
        self.send_gcs_command(GCSCommand.ABORT_LANDING)

    # ========== 回调管理 ==========

    def add_environment_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """添加环境数据更新回调"""
        if callback not in self.env_callbacks:
            self.env_callbacks.append(callback)
            self.log(f"添加环境数据回调: {callback.__name__ if hasattr(callback, '__name__') else 'anonymous'}")

    def remove_environment_callback(self, callback: Callable):
        """移除环境数据回调"""
        if callback in self.env_callbacks:
            self.env_callbacks.remove(callback)
            self.log("移除环境数据回调")

    def add_status_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """添加状态数据更新回调"""
        if callback not in self.status_callbacks:
            self.status_callbacks.append(callback)
            self.log(f"添加状态数据回调: {callback.__name__ if hasattr(callback, '__name__') else 'anonymous'}")

    def remove_status_callback(self, callback: Callable):
        """移除状态数据回调"""
        if callback in self.status_callbacks:
            self.status_callbacks.remove(callback)
            self.log("移除状态数据回调")

    def _notify_env_callbacks(self):
        """通知所有环境数据回调函数"""
        for callback in self.env_callbacks:
            try:
                callback(self.environment_data.copy())
            except Exception as e:
                self.log(f"环境数据回调执行错误: {e}", "ERROR")

    def _notify_status_callbacks(self):
        """通知所有状态数据回调函数"""
        for callback in self.status_callbacks:
            try:
                callback(self.uav_nest_status.copy())
            except Exception as e:
                self.log(f"状态数据回调执行错误: {e}", "ERROR")

    # ========== 数据查询接口 ==========

    def get_environment_data(self) -> Dict[str, Any]:
        """获取机巢环境数据（包含解码后的 gcs_order）"""
        return self.environment_data.copy()

    def get_gcs_order_decoded(self) -> Optional[GCSOrderDecoded]:
        """⭐ 获取解码后的 gcs_order"""
        return self.environment_data.get("gcs_order_decoded")

    def get_uav_nest_status(self) -> Dict[str, Any]:
        """获取无人机-机巢状态"""
        return self.uav_nest_status.copy()

    def get_wind_info(self) -> Dict[str, float]:
        """获取风力信息"""
        return {
            "direction": self.environment_data["wind_direction"],
            "speed": self.environment_data["wind_speed"],
            "valid": self.environment_data["data_valid"]
        }

    def get_weather_summary(self) -> Dict[str, Any]:
        """获取天气概况"""
        return {
            "temperature": self.environment_data["nest_temperature"],
            "pressure": self.environment_data["atmospheric_pressure"],
            "rainfall": self.environment_data["rainfall"],
            "wind_speed": self.environment_data["wind_speed"],
            "wind_direction": self.environment_data["wind_direction"],
            "valid": self.environment_data["data_valid"],
            "last_update": self.environment_data["last_update"]
        }

    def is_weather_suitable_for_flight(self,
                                       max_wind_speed: float = 10.0,
                                       max_rainfall: float = 1.0) -> Dict[str, Any]:
        """判断天气是否适合飞行"""
        if not self.environment_data["data_valid"]:
            return {
                "suitable": False,
                "reason": "数据无效",
                "wind_ok": False,
                "rain_ok": False
            }

        wind_speed = self.environment_data["wind_speed"]
        rainfall = self.environment_data["rainfall"]

        wind_ok = wind_speed <= max_wind_speed
        rain_ok = rainfall <= max_rainfall
        suitable = wind_ok and rain_ok

        reason = []
        if not wind_ok:
            reason.append(f"风速过大({wind_speed:.1f} m/s)")
        if not rain_ok:
            reason.append(f"降雨量过大({rainfall:.1f} mm/h)")

        return {
            "suitable": suitable,
            "reason": ", ".join(reason) if reason else "天气适宜",
            "wind_ok": wind_ok,
            "rain_ok": rain_ok,
            "wind_speed": wind_speed,
            "rainfall": rainfall
        }

    def decode_status_flags(self, status: Optional[int] = None) -> Dict[str, bool]:
        """解码状态标志位"""
        if status is None:
            status = self.uav_nest_status["status"]

        return {
            "door_open": bool(status & 0x0001),
            "charging": bool(status & 0x0002),
            "uav_present": bool(status & 0x0004),
            "emergency": bool(status & 0x0008),
            "maintenance": bool(status & 0x0010),
            "ready": bool(status & 0x0020),
        }

    def get_statistics(self) -> Dict[str, Any]:
        """获取模块统计信息"""
        return {
            "env_message_count": self.env_message_count,
            "status_message_count": self.status_message_count,
            "env_data_valid": self.environment_data["data_valid"],
            "status_data_valid": self.uav_nest_status["data_valid"],
            "env_callbacks": len(self.env_callbacks),
            "status_callbacks": len(self.status_callbacks),
            "flight_control_linked": self.flight_control is not None
        }

    # ========== 空闲任务 ==========

    def idle_task(self, dispatcher: MessageDispatcher):
        """空闲任务：定期检查数据超时状态"""
        current_time = time.time()

        if self.environment_data["data_valid"]:
            if current_time - self.environment_data["last_update"] > self.data_timeout:
                self.environment_data["data_valid"] = False
                self.log("机巢环境数据超时", "WARNING")

        if self.uav_nest_status["data_valid"]:
            if current_time - self.uav_nest_status["last_update"] > self.data_timeout:
                self.uav_nest_status["data_valid"] = False
                self.log("无人机-机巢状态数据超时", "WARNING")

    # ========== 生命周期方法 ==========

    def initialize(self):
        """模块初始化"""
        self.log("初始化机巢遥测模块")

    def cleanup(self):
        """模块清理"""
        self.env_callbacks.clear()
        self.status_callbacks.clear()
        self.log("清理机巢遥测模块")
