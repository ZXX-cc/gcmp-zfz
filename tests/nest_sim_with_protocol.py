"""
机巢设备模拟器 - 支持 gcs_order 位域协议
nest_sim_with_protocol.py

⭐ 新增功能：
1. 导入 gcs_order_protocol 模块
2. 支持解析和编码 gcs_order 位域
3. 支持接收地面站命令
4. 支持发送机巢状态
5. 保留原有的主动发起协议逻辑
"""
import time
import random
import os
import sys
import threading
import socket
from enum import Enum

# ⭐ 在导入pymavlink之前加载dialect
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dialect_path = os.path.join(project_root, 'generated_dialect')

if not os.path.exists(dialect_path):
    print(f"❌ 未找到dialect目录: {dialect_path}")
    print("   请先运行: python mavlink_definitions/generate_dialect.py")
    sys.exit(1)

if dialect_path not in sys.path:
    sys.path.insert(0, dialect_path)
    print(f"✅ 已添加dialect路径: {dialect_path}")

os.environ['MAVLINK20'] = '1'

# 导入自定义dialect
try:
    import drone_nest
    print(f"✅ 已导入自定义dialect: drone_nest")
except ImportError as e:
    print(f"❌ 导入dialect失败: {e}")
    sys.exit(1)

# ⭐ 导入 gcs_order 协议模块
# ⭐ 导入 gcs_order 协议模块
try:
    from gcs_order_protocol import (
        GCSOrderCodec,
        GCSCommand,
        DoorState,
        NestStatusBit,  # ✅ 正确：使用新名称
        GCSOrderDecoded
    )
    print(f"✅ 已导入 gcs_order_protocol 模块")
except ImportError as e:
    print(f"❌ 导入 gcs_order_protocol 失败: {e}")
    print("   请确保 gcs_order_protocol.py 在 generated_dialect 目录下")
    sys.exit(1)


from pymavlink import mavutil


class NestProtocolState(Enum):
    """机巢协议状态机 - 主动发起模式"""
    SEND_READY = 0         # 发送准备信号 gcs_order=3
    WAIT_READY_ACK = 1     # 等待GCS确认 gcs_order=1
    SEND_TAKEOFF_REQ = 2   # 发送起飞请求 gcs_order=2
    WAIT_TAKEOFF_ACK = 3   # 等待GCS执行确认 gcs_order=5
    COMPLETED = 4          # 完成
    IDLE = 5               # 空闲（协议完成后）


class DroneNestSimulator:
    """机巢模拟器 - 支持 gcs_order 位域协议"""

    def __init__(self, connection_string: str = "tcpin:0.0.0.0:9980",
                 system_id: int = 101, component_id: int = 1):
        self.connection_string = connection_string
        self.system_id = system_id
        self.component_id = component_id
        self.sock = None
        self.conn = None
        self.file = None
        self.mav = None
        self.running = False

        # 模拟数据
        self.base_temp = 25.0
        self.base_wind_speed = 3.0
        self.base_pressure = 101.3
        self.rel_alt = 0.0
        self.status = 0

        # ⭐ gcs_order 编解码器
        self.gcs_codec = GCSOrderCodec()

        # ⭐ 机巢状态（用于编码 gcs_order）
        self.door_state = DoorState.CLOSED  # 舱门状态
        self.homing = False                  # 归中状态
        self.charging = False                # 充电状态
        self.estop = False                   # 急停状态
        self.plc_ready = False               # PLC备飞状态
        self.allow_takeoff = False           # 允许起飞
        self.takeoff_in_progress = False     # 起飞流程执行中
        self.landing_in_progress = False     # 降落流程执行中

        # 协议状态（原有逻辑）
        self.protocol_state = NestProtocolState.SEND_READY
        self.gcs_order = 0
        self.auto_protocol_enabled = False

        # 接收线程
        self.receive_thread = None

        # 接收缓冲区
        self.recv_buffer = bytearray()

        # 记录最后发送的指令时间（用于重传）
        self.last_order_sent_time = 0
        self.order_retry_interval = 2.0

        # 启动延迟（连接后等待N秒再发送协议）
        self.protocol_start_delay = 3.0
        self.protocol_start_time = 0

        # ⭐ 命令处理计数（用于调试）
        self.command_received_count = 0

    def connect(self):
        """连接并创建MAVLink实例"""
        try:
            print(f"\n🔌 正在连接机巢模拟器: {self.connection_string}")

            if self.connection_string.startswith('tcpin:'):
                parts = self.connection_string.replace('tcpin:', '').split(':')
                host = parts[0] if len(parts) > 1 else '0.0.0.0'
                port = int(parts[-1])

                self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                self.sock.bind((host, port))
                self.sock.listen(1)
                print(f"⏳ 监听 {host}:{port}，等待客户端连接...")

                self.conn, addr = self.sock.accept()
                print(f"✅ 客户端已连接: {addr}")
                self.file = self.conn.makefile('rwb', buffering=0)

            elif self.connection_string.startswith('udpout:'):
                self.file = mavutil.mavlink_connection(
                    self.connection_string,
                    source_system=self.system_id,
                    source_component=self.component_id
                ).file

            else:
                print(f"⚠️ 不支持的连接类型: {self.connection_string}")
                return False

            # 创建MAVLink实例
            self.mav = drone_nest.MAVLink(
                self.file,
                srcSystem=self.system_id,
                srcComponent=self.component_id
            )

            # 验证自定义消息方法
            if not hasattr(self.mav, 'drone_nest_environment_send'):
                print("❌ 缺少 drone_nest_environment_send 方法")
                return False

            if not hasattr(self.mav, 'uav_and_nest_send'):
                print("❌ 缺少 uav_and_nest_send 方法")
                return False

            print(f"✅ 机巢模拟器已就绪 (ID={self.system_id})")
            print(f"✅ 自定义消息方法:")
            print(f"   • drone_nest_environment_send ✓")
            print(f"   • uav_and_nest_send ✓")

            # 先设置 running = True
            self.running = True

            # 再启动接收线程
            self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
            self.receive_thread.start()

            # 等待接收线程真正启动
            time.sleep(0.1)

            print(f"✅ 接收线程已启动")

            return True

        except Exception as e:
            print(f"❌ 连接失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _receive_loop(self):
        """接收线程 - 正确的消息解析"""
        print("[接收线程] 已启动")

        while self.running:
            try:
                if self.conn:
                    self.conn.settimeout(0.1)
                    data = self.conn.recv(4096)

                    if data:
                        # 使用缓冲区 + 逐字节解析
                        self.recv_buffer.extend(data)

                        # 尝试解析缓冲区中的所有消息
                        while len(self.recv_buffer) > 0:
                            if len(self.recv_buffer) < 8:
                                break

                            # 逐字节解析
                            parsed = False
                            for i, byte in enumerate(self.recv_buffer):
                                msg = self.mav.parse_char(bytes([byte]))
                                if msg:
                                    self._handle_received_message(msg)
                                    # 移除已解析的字节
                                    self.recv_buffer = self.recv_buffer[i+1:]
                                    parsed = True
                                    break

                            if not parsed:
                                # 没有找到完整消息，保留缓冲区
                                break

            except socket.timeout:
                pass  # 正常超时
            except Exception as e:
                if "timeout" not in str(e).lower():
                    print(f"⚠️ 接收异常: {e}")

            time.sleep(0.01)

        print("[接收线程] 已退出")

    def _handle_received_message(self, msg):
        """⭐ 处理接收到的消息（集成 gcs_order 解析）"""
        try:
            msg_type = msg.get_type()

            print(f"📩 [调试] 收到消息: {msg_type}, sysid={msg.get_srcSystem()}")

            if msg_type == 'DRONE_NEST_ENVIRONMENT':
                received_order = msg.gcs_order
                self.command_received_count += 1

                # ⭐ 解析 gcs_order（地面站命令）
                commands = self.gcs_codec.decode_gcs_commands(received_order)

                print(f"📩 收到GCS命令: gcs_order=0x{received_order:08X} (二进制: {received_order:032b})")
                if commands:
                    print(f"   解析命令: {commands}")
                    self._handle_gcs_commands(commands)

                # ⭐ 原有协议逻辑（兼容旧版本）
                if received_order == 1 and self.protocol_state == NestProtocolState.WAIT_READY_ACK:
                    print("✅ GCS已确认准备就绪 (gcs_order=1)")
                    self.protocol_state = NestProtocolState.SEND_TAKEOFF_REQ
                    self.last_order_sent_time = 0

                elif received_order == 5 and self.protocol_state == NestProtocolState.WAIT_TAKEOFF_ACK:
                    print("✅ GCS已确认起飞请求 (gcs_order=5)，协议完成")
                    self.protocol_state = NestProtocolState.COMPLETED
                    self.auto_protocol_enabled = False

            else:
                print(f"📩 收到其他消息: {msg_type}")

        except Exception as e:
            print(f"⚠️ 处理消息失败: {e}")
            import traceback
            traceback.print_exc()

    def _handle_gcs_commands(self, commands: list):
        """
        ⭐ 处理地面站命令

        Args:
            commands: GCSCommand 名称列表
        """
        try:
            for cmd_name in commands:
                print(f"🎛️ 执行命令: {cmd_name}")

                if cmd_name == 'TAKEOFF_OPEN':
                    # 开盖命令（起飞命令）
                    self.door_state = DoorState.OPEN
                    self.plc_ready = True
                    self.allow_takeoff = True
                    self.takeoff_in_progress = True
                    print("   ✅ 舱门打开，PLC就绪，允许起飞，起飞流程开始")

                elif cmd_name == 'MANUAL_OPEN':
                    # 手动开盖
                    self.door_state = DoorState.OPEN
                    print("   ✅ 舱门已打开")

                elif cmd_name == 'MANUAL_CLOSE':
                    # 手动关盖
                    self.door_state = DoorState.CLOSED
                    print("   ✅ 舱门已关闭")

                elif cmd_name == 'MANUAL_CHARGE':
                    # 手动充电
                    self.charging = True
                    print("   ✅ 充电已启动")

                elif cmd_name == 'MANUAL_POWER_OFF':
                    # 手动下电
                    self.charging = False
                    print("   ✅ 已下电")

                elif cmd_name == 'MANUAL_ESTOP':
                    # 手动急停
                    self.estop = not self.estop
                    self.takeoff_in_progress = False
                    self.landing_in_progress = False
                    print("   🚨 急停已触发")

                elif cmd_name == 'MANUAL_INIT':
                    # 手动设备初始化（归中）
                    self.homing = True
                    print("   ✅ 设备已归中")

                elif cmd_name == 'ABORT_TAKEOFF':
                    # 手动终止起飞
                    self.takeoff_in_progress = False
                    print("   ✅ 起飞流程已终止")

                elif cmd_name == 'ABORT_LANDING':
                    # 手动终止降落
                    self.landing_in_progress = False
                    print("   ✅ 降落流程已终止")

        except Exception as e:
            print(f"⚠️ 处理命令失败: {e}")
            import traceback
            traceback.print_exc()

    def send_drone_nest_environment(self, gcs_order: int = None):
        """⭐ 发送环境数据 (ID=12000) - 集成 gcs_order 状态编码"""
        try:
            # 生成随机环境数据
            nest_temperature = self.base_temp + random.uniform(-2, 2)
            wind_direction = random.uniform(0, 360)
            wind_speed = max(0, self.base_wind_speed + random.uniform(-1, 2))
            atmospheric_pressure = self.base_pressure + random.uniform(-0.5, 0.5)
            rainfall = random.uniform(0, 5) if random.random() > 0.7 else 0.0
            ac_temp = random.randint(18, 26)

            # ⭐ gcs_order 编码逻辑
            if gcs_order is None:
                if self.auto_protocol_enabled:
                    # 原有协议逻辑
                    current_time = time.time()

                    if self.protocol_start_time > 0:
                        if current_time - self.protocol_start_time < self.protocol_start_delay:
                            gcs_order = 0
                            return

                    if self.protocol_state == NestProtocolState.SEND_READY:
                        gcs_order = 3
                        print(f"📤 [协议] 发送准备信号: gcs_order=3")
                        self.protocol_state = NestProtocolState.WAIT_READY_ACK
                        self.last_order_sent_time = current_time

                    elif self.protocol_state == NestProtocolState.WAIT_READY_ACK:
                        if current_time - self.last_order_sent_time > self.order_retry_interval:
                            gcs_order = 3
                            print(f"🔄 [协议] 重传准备信号: gcs_order=3")
                            self.last_order_sent_time = current_time
                        else:
                            gcs_order = 0

                    elif self.protocol_state == NestProtocolState.SEND_TAKEOFF_REQ:
                        gcs_order = 2
                        print(f"📤 [协议] 发送起飞请求: gcs_order=2")
                        self.protocol_state = NestProtocolState.WAIT_TAKEOFF_ACK
                        self.last_order_sent_time = current_time

                    elif self.protocol_state == NestProtocolState.WAIT_TAKEOFF_ACK:
                        if current_time - self.last_order_sent_time > self.order_retry_interval:
                            gcs_order = 2
                            print(f"🔄 [协议] 重传起飞请求: gcs_order=2")
                            self.last_order_sent_time = current_time
                        else:
                            gcs_order = 0

                    else:
                        gcs_order = 0
                else:
                    # ⭐ 新协议：编码机巢状态
                    gcs_order = self.gcs_codec.encode_nest_status(
                        door_state=self.door_state,
                        homing=self.homing,
                        charging=self.charging,
                        estop=self.estop,
                        plc_ready=self.plc_ready,
                        allow_takeoff=self.allow_takeoff,
                        takeoff_in_progress=self.takeoff_in_progress,
                        landing_in_progress=self.landing_in_progress
                    )

            # 发送消息
            self.mav.drone_nest_environment_send(
                gcs_order,  # ⭐ 修正参数顺序（gcs_order 在前）
                nest_temperature,
                wind_direction,
                wind_speed,
                atmospheric_pressure,
                rainfall,
                ac_temp
            )

        except Exception as e:
            print(f"⚠️ 发送环境数据失败: {e}")
            import traceback
            traceback.print_exc()

    def send_uav_and_nest(self):
        """发送状态数据 (ID=12002)"""
        try:
            self.rel_alt += random.uniform(-0.5, 0.5)
            self.rel_alt = max(0, min(100, self.rel_alt))

            door_open = 1 if self.door_state == DoorState.OPEN else 0
            charging = 1 if self.charging else 0
            uav_inside = 1 if self.rel_alt < 1.0 else 0
            self.status = (door_open << 0) | (charging << 1) | (uav_inside << 2)

            self.mav.uav_and_nest_send(
                self.rel_alt,
                self.status
            )

        except Exception as e:
            print(f"⚠️ 发送状态数据失败: {e}")
            import traceback
            traceback.print_exc()

    def start_protocol(self, delay: float = None):
        """启动协议流程（主动发起）"""
        if self.auto_protocol_enabled:
            print("⚠️ 协议已在运行中")
            return

        if delay is not None:
            self.protocol_start_delay = delay

        print("\n" + "="*70)
        print("🚀 启动一键启航协议（主动发起）")
        print("="*70)
        print("协议流程:")
        print(f"  0. 等待 {self.protocol_start_delay} 秒（让GCS准备好）")
        print("  1. 机巢发送 gcs_order=3 (准备信号)")
        print("  2. 等待 GCS 响应 gcs_order=1 (确认准备)")
        print("  3. 机巢发送 gcs_order=2 (起飞请求)")
        print("  4. 等待 GCS 响应 gcs_order=5 (执行确认)")
        print("="*70 + "\n")

        self.auto_protocol_enabled = True
        self.protocol_state = NestProtocolState.SEND_READY
        self.protocol_start_time = time.time()
        self.last_order_sent_time = 0

    def simulate_takeoff_sequence(self):
        """⭐ 模拟起飞流程"""
        print("\n🛫 开始模拟起飞流程...")

        # 1. 开盖
        self.door_state = DoorState.OPEN
        print("  1️⃣ 舱门打开")
        time.sleep(1)

        # 2. 归中
        self.homing = True
        print("  2️⃣ 夹持机构归中")
        time.sleep(1)

        # 3. PLC就绪
        self.plc_ready = True
        print("  3️⃣ PLC备飞就绪")
        time.sleep(1)

        # 4. 允许起飞
        self.allow_takeoff = True
        print("  4️⃣ 允许起飞")
        time.sleep(1)

        # 5. 起飞中
        self.takeoff_in_progress = True
        print("  5️⃣ 起飞流程执行中")
        time.sleep(3)

        # 6. 完成
        self.takeoff_in_progress = False
        print("  6️⃣ 起飞完成")

    def simulate_landing_sequence(self):
        """⭐ 模拟降落流程"""
        print("\n🛬 开始模拟降落流程...")

        # 1. 降落中
        self.landing_in_progress = True
        print("  1️⃣ 降落流程执行中")
        time.sleep(3)

        # 2. 归中
        self.homing = True
        print("  2️⃣ 夹持机构归中")
        time.sleep(1)

        # 3. 关盖
        self.door_state = DoorState.CLOSED
        print("  3️⃣ 舱门关闭")
        time.sleep(1)

        # 4. 充电
        self.charging = True
        print("  4️⃣ 开始充电")
        time.sleep(1)

        # 5. 完成
        self.landing_in_progress = False
        self.allow_takeoff = False
        self.plc_ready = False
        print("  5️⃣ 降落完成")

    def run(self, update_rate: float = 0.1, interactive: bool = False, auto_start: bool = False):
        """运行模拟器主循环"""
        if not self.mav:
            print("❌ 请先调用 connect() 方法")
            return

        print(f"\n{'='*70}")
        print(f"🏠 机巢模拟器运行中 (ID={self.system_id})")
        print(f"{'='*70}")
        print("📡 发送消息:")
        print("  • DRONE_NEST_ENVIRONMENT (ID=12000)")
        print("  • UAV_AND_NEST (ID=12002)")

        if interactive:
            print(f"\n⌨️  交互命令:")
            print("  • 输入 'start' - 启动协议流程")
            print("  • 输入 'stop' - 停止协议")
            print("  • 输入 'takeoff' - 模拟起飞流程")
            print("  • 输入 'landing' - 模拟降落流程")
            print("  • 输入 'open' - 打开舱门")
            print("  • 输入 'close' - 关闭舱门")
            print("  • 输入 'charge' - 启动充电")
            print("  • 输入 'estop' - 触发急停")
            print("  • 输入 'status' - 显示当前状态")

        print(f"\n⏹️  按 Ctrl+C 停止\n")

        # 自动启动协议
        if auto_start:
            self.start_protocol()

        loop_count = 0

        # 交互式输入线程
        if interactive:
            def input_thread():
                while self.running:
                    try:
                        cmd = input().strip().lower()

                        if cmd == 'start':
                            self.start_protocol()
                        elif cmd == 'stop':
                            self.auto_protocol_enabled = False
                            self.protocol_state = NestProtocolState.IDLE
                            print("✅ 已停止协议")
                        elif cmd == 'takeoff':
                            threading.Thread(target=self.simulate_takeoff_sequence, daemon=True).start()
                        elif cmd == 'landing':
                            threading.Thread(target=self.simulate_landing_sequence, daemon=True).start()
                        elif cmd == 'open':
                            self.door_state = DoorState.OPEN
                            print("✅ 舱门已打开")
                        elif cmd == 'close':
                            self.door_state = DoorState.CLOSED
                            print("✅ 舱门已关闭")
                        elif cmd == 'charge':
                            self.charging = not self.charging
                            print(f"✅ 充电: {'启动' if self.charging else '停止'}")
                        elif cmd == 'estop':
                            self.estop = not self.estop
                            print(f"🚨 急停: {'激活' if self.estop else '解除'}")
                        elif cmd == 'status':
                            self._print_status()
                        else:
                            print(f"⚠️ 未知命令: {cmd}")

                    except EOFError:
                        break

            threading.Thread(target=input_thread, daemon=True).start()

        try:
            while self.running:
                loop_count += 1

                # 发送消息
                self.send_drone_nest_environment()
                self.send_uav_and_nest()

                # 每100次循环打印状态
                if loop_count % 100 == 0:
                    door = "🚪🟢" if self.door_state == DoorState.OPEN else "🚪🔴"
                    charge = "🔋🟢" if self.charging else "🔋🔴"
                    inside = "✈️🏠" if (self.status & 0x04) else "✈️🌤️"
                    protocol_status = f"[协议: {self.protocol_state.name}]" if self.auto_protocol_enabled else ""

                    print(f"📊 [循环 {loop_count}] "
                          f"温度={self.base_temp:.1f}°C, "
                          f"高度={self.rel_alt:.1f}m "
                          f"{door} {charge} {inside} "
                          f"{protocol_status}")

                time.sleep(update_rate)

        except KeyboardInterrupt:
            print("\n\n🛑 收到停止信号...")
        finally:
            self.stop()

    def _print_status(self):
        """⭐ 打印当前机巢状态"""
        print("\n" + "="*70)
        print("📊 机巢当前状态")
        print("="*70)

        # 编码当前状态
        gcs_order = self.gcs_codec.encode_nest_status(
            door_state=self.door_state,
            homing=self.homing,
            charging=self.charging,
            estop=self.estop,
            plc_ready=self.plc_ready,
            allow_takeoff=self.allow_takeoff,
            takeoff_in_progress=self.takeoff_in_progress,
            landing_in_progress=self.landing_in_progress
        )

        # 解码验证
        decoded = self.gcs_codec.decode_nest_status(gcs_order)

        print(f"gcs_order: 0x{gcs_order:08X} (二进制: {gcs_order:032b})")
        print(f"\n{decoded}")
        print(f"\n环境数据:")
        print(f"  • 温度: {self.base_temp:.1f}°C")
        print(f"  • 风速: {self.base_wind_speed:.1f} m/s")
        print(f"  • 气压: {self.base_pressure:.1f} kPa")
        print(f"  • 高度: {self.rel_alt:.1f} m")
        print(f"\n统计:")
        print(f"  • 接收命令次数: {self.command_received_count}")
        print("="*70 + "\n")

    def stop(self):
        """停止模拟器并清理资源"""
        print("\n正在停止模拟器...")
        self.running = False

        if self.receive_thread and self.receive_thread.is_alive():
            self.receive_thread.join(timeout=2.0)
            print("✅ 接收线程已停止")

        if self.file:
            try:
                self.file.close()
            except:
                pass

        if self.conn:
            try:
                self.conn.close()
            except:
                pass

        if self.sock:
            try:
                self.sock.close()
            except:
                pass

                print("✅ 模拟器已停止")

def main():
            """主函数 - 启动模拟器"""
            import argparse

            parser = argparse.ArgumentParser(description='机巢设备模拟器 - 支持 gcs_order 位域协议')
            parser.add_argument('--connection', type=str, default='tcpin:0.0.0.0:9980',
                                help='连接字符串 (默认: tcpin:0.0.0.0:9980)')
            parser.add_argument('--sysid', type=int, default=101,
                                help='系统ID (默认: 101)')
            parser.add_argument('--compid', type=int, default=1,
                                help='组件ID (默认: 1)')
            parser.add_argument('--rate', type=float, default=0.1,
                                help='更新频率/秒 (默认: 0.1)')
            parser.add_argument('--interactive', action='store_true',
                                help='启用交互模式')
            parser.add_argument('--auto-start', action='store_true',
                                help='自动启动协议流程')
            parser.add_argument('--protocol-delay', type=float, default=3.0,
                                help='协议启动延迟/秒 (默认: 3.0)')

            args = parser.parse_args()

            print("\n" + "=" * 70)
            print("🏠 机巢设备模拟器 - 支持 gcs_order 位域协议")
            print("=" * 70)
            print(f"📡 连接字符串: {args.connection}")
            print(f"🆔 系统ID: {args.sysid}")
            print(f"⏱️  更新频率: {args.rate} 秒")
            print(f"⌨️  交互模式: {'启用' if args.interactive else '禁用'}")
            print(f"🚀 自动启动: {'是' if args.auto_start else '否'}")
            print("=" * 70 + "\n")

            # 创建模拟器实例
            simulator = DroneNestSimulator(
                connection_string=args.connection,
                system_id=args.sysid,
                component_id=args.compid
            )

            # 设置协议启动延迟
            simulator.protocol_start_delay = args.protocol_delay

            # 连接
            if not simulator.connect():
                print("❌ 连接失败，退出")
                return

            # 等待连接稳定
            time.sleep(0.5)

            # 运行模拟器
            try:
                simulator.run(
                    update_rate=args.rate,
                    interactive=args.interactive,
                    auto_start=args.auto_start
                )
            except Exception as e:
                print(f"\n❌ 运行异常: {e}")
                import traceback
                traceback.print_exc()
            finally:
                simulator.stop()

if __name__ == '__main__':
    main()

