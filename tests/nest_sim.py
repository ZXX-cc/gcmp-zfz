"""
机巢设备模拟器 - 使用生成的自定义dialect
"""
import time
import random
import os
import sys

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

# ⭐ 设置MAVLink 2.0但不设置DIALECT
os.environ['MAVLINK20'] = '1'
# ❌ 不要设置这个: os.environ['MAVLINK_DIALECT'] = 'drone_nest'

# 先导入自定义dialect模块
try:
    import drone_nest
    print(f"✅ 已导入自定义dialect: drone_nest")
except ImportError as e:
    print(f"❌ 导入dialect失败: {e}")
    sys.exit(1)

# 然后导入pymavlink（使用默认dialect）
from pymavlink import mavutil


class DroneNestSimulator:
    """机巢模拟器"""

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

    def connect(self):
        """连接并创建MAVLink实例"""
        try:
            print(f"\n🔌 正在连接机巢模拟器: {self.connection_string}")

            # 解析连接字符串
            if self.connection_string.startswith('tcpin:'):
                # TCP服务器模式
                parts = self.connection_string.replace('tcpin:', '').split(':')
                host = parts[0] if len(parts) > 1 else '0.0.0.0'
                port = int(parts[-1])

                # 创建TCP服务器
                import socket
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                self.sock.bind((host, port))
                self.sock.listen(1)
                print(f"⏳ 监听 {host}:{port}，等待客户端连接...")

                # 等待连接
                self.conn, addr = self.sock.accept()
                print(f"✅ 客户端已连接: {addr}")

                # 创建file对象
                self.file = self.conn.makefile('rwb', buffering=0)

            elif self.connection_string.startswith('udpout:'):
                # UDP输出模式
                self.file = mavutil.mavlink_connection(
                    self.connection_string,
                    source_system=self.system_id,
                    source_component=self.component_id
                ).file

            else:
                print(f"⚠️ 不支持的连接类型: {self.connection_string}")
                return False

            # ⭐ 使用自定义dialect的MAVLink类包装file对象
            self.mav = drone_nest.MAVLink(
                self.file,
                srcSystem=self.system_id,
                srcComponent=self.component_id
            )

            # 验证自定义消息方法
            if not hasattr(self.mav, 'drone_nest_environment_send'):
                print("❌ 缺少 drone_nest_environment_send 方法")
                available = [m for m in dir(self.mav) if m.endswith('_send')][:10]
                print(f"   可用方法示例: {available}")
                return False

            if not hasattr(self.mav, 'uav_and_nest_send'):
                print("❌ 缺少 uav_and_nest_send 方法")
                return False

            print(f"✅ 机巢模拟器已就绪 (ID={self.system_id})")
            print(f"✅ 自定义消息方法:")
            print(f"   • drone_nest_environment_send ✓")
            print(f"   • uav_and_nest_send ✓")

            return True

        except Exception as e:
            print(f"❌ 连接失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def send_drone_nest_environment(self):
        """发送环境数据 (ID=12000)"""
        try:
            # 生成随机环境数据
            nest_temperature = self.base_temp + random.uniform(-2, 2)
            wind_direction = random.uniform(0, 360)
            wind_speed = max(0, self.base_wind_speed + random.uniform(-1, 2))
            atmospheric_pressure = self.base_pressure + random.uniform(-0.5, 0.5)
            rainfall = random.uniform(0, 5) if random.random() > 0.7 else 0.0
            ac_temp = random.randint(18, 26)
            gcs_order = random.randint(0, 10)

            # ⭐ 调用自定义dialect的发送方法
            self.mav.drone_nest_environment_send(
                nest_temperature,
                wind_direction,
                wind_speed,
                atmospheric_pressure,
                rainfall,
                ac_temp,
                gcs_order
            )

        except Exception as e:
            print(f"⚠️ 发送环境数据失败: {e}")

    def send_uav_and_nest(self):
        """发送状态数据 (ID=12002)"""
        try:
            # 模拟UAV状态变化
            self.rel_alt += random.uniform(-0.5, 0.5)
            self.rel_alt = max(0, min(100, self.rel_alt))

            # 状态位：bit0=门, bit1=充电, bit2=UAV在内
            door_open = random.choice([0, 1])
            charging = random.choice([0, 1])
            uav_inside = 1 if self.rel_alt < 1.0 else 0
            self.status = (door_open << 0) | (charging << 1) | (uav_inside << 2)

            # ⭐ 调用自定义dialect的发送方法
            self.mav.uav_and_nest_send(
                self.rel_alt,
                self.status
            )

        except Exception as e:
            print(f"⚠️ 发送状态数据失败: {e}")

    def run(self, update_rate: float = 1.0):
        """运行模拟器主循环"""
        if not self.mav:
            print("❌ 请先调用 connect() 方法")
            return

        self.running = True

        print(f"\n{'='*70}")
        print(f"🏠 机巢模拟器运行中 (ID={self.system_id})")
        print(f"{'='*70}")
        print("📡 发送消息:")
        print("  • DRONE_NEST_ENVIRONMENT (ID=12000)")
        print("    - 温度、风速、风向、气压、降雨、空调温度、GCS指令")
        print("  • UAV_AND_NEST (ID=12002)")
        print("    - 相对高度、状态标志")
        print(f"\n⏹️  按 Ctrl+C 停止\n")

        loop_count = 0

        try:
            while self.running:
                loop_count += 1

                # 发送两种自定义消息
                self.send_drone_nest_environment()
                self.send_uav_and_nest()

                # 每10次循环打印状态
                if loop_count % 10 == 0:
                    door = "🚪🟢" if (self.status & 0x01) else "🚪🔴"
                    charge = "🔋🟢" if (self.status & 0x02) else "🔋🔴"
                    inside = "✈️🏠" if (self.status & 0x04) else "✈️🌤️"

                    print(f"📊 [循环 {loop_count}] "
                          f"温度={self.base_temp:.1f}°C, "
                          f"高度={self.rel_alt:.1f}m "
                          f"{door} {charge} {inside}")

                time.sleep(update_rate)

        except KeyboardInterrupt:
            print("\n\n🛑 收到停止信号...")
        finally:
            self.stop()

    def stop(self):
        """停止模拟器并清理资源"""
        self.running = False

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

        print("✅ 机巢模拟器已停止")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(
        description="机巢设备模拟器 - 发送自定义MAVLink消息",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python nest_sim.py                                    # 默认TCP服务器
  python nest_sim.py --connection tcpin:0.0.0.0:9980   # 指定TCP端口
  python nest_sim.py --connection udpout:127.0.0.1:8800  # UDP模式
  python nest_sim.py --rate 0.5                         # 每0.5秒发送
        """
    )

    parser.add_argument(
        '--connection',
        default='tcpin:0.0.0.0:9980',
        help='连接字符串 (tcpin:HOST:PORT 或 udpout:HOST:PORT)'
    )
    parser.add_argument(
        '--system-id',
        type=int,
        default=101,
        help='系统ID (默认: 101)'
    )
    parser.add_argument(
        '--rate',
        type=float,
        default=0.1,
        help='消息发送间隔/秒 (默认: 1.0)'
    )

    args = parser.parse_args()

    print("=" * 70)
    print("🏠 机巢设备模拟器")
    print("=" * 70)
    print(f"配置:")
    print(f"  • 连接: {args.connection}")
    print(f"  • 系统ID: {args.system_id}")
    print(f"  • 发送间隔: {args.rate}秒")
    print("=" * 70)

    # 创建并运行模拟器
    simulator = DroneNestSimulator(
        connection_string=args.connection,
        system_id=args.system_id
    )

    if simulator.connect():
        simulator.run(update_rate=args.rate)
    else:
        print("\n❌ 模拟器启动失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
