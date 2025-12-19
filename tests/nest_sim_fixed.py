"""
机巢设备模拟器 - 使用生成的dialect
"""
import time
import random
import os
import sys

# ⭐ 添加生成的dialect到路径（必须在导入pymavlink之前）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dialect_path = os.path.join(project_root, 'generated_dialect')

if not os.path.exists(dialect_path):
    print(f"❌ 未找到dialect目录: {dialect_path}")
    print("   请先运行: python mavlink_definitions/generate_dialect.py")
    sys.exit(1)

if dialect_path not in sys.path:
    sys.path.insert(0, dialect_path)
    print(f"✅ 已添加dialect路径: {dialect_path}")

# ⭐ 设置环境变量
os.environ['MAVLINK20'] = '1'

# 导入生成的dialect
try:
    import drone_nest

    print(f"✅ 已导入自定义dialect: drone_nest")
except ImportError as e:
    print(f"❌ 导入dialect失败: {e}")
    sys.exit(1)

from pymavlink import mavutil


class DroneNestSimulator:
    """机巢模拟器 - 使用生成的dialect"""

    def __init__(self, connection_string: str = "udp:127.0.0.1:8800",
                 system_id: int = 101, component_id: int = 1):
        """
        初始化机巢模拟器

        Args:
            connection_string: MAVLink连接字符串
            system_id: 系统ID（机巢ID）
            component_id: 组件ID
        """
        self.connection_string = connection_string
        self.system_id = system_id
        self.component_id = component_id
        self.master = None
        self.running = False

        # 模拟数据基准值
        self.base_temp = 25.0
        self.base_wind_speed = 3.0
        self.base_pressure = 101.3

        # UAV状态
        self.rel_alt = 0.0
        self.status = 0

    def connect(self):
        """连接到MAVLink"""
        try:
            print(f"\n🔌 正在连接机巢模拟器: {self.connection_string}")

            # ⭐ 使用自定义dialect创建连接
            self.master = drone_nest.MAVLink(
                mavutil.mavlink_connection(
                    self.connection_string,
                    source_system=self.system_id,
                    source_component=self.component_id
                )
            )

            # 验证方法是否存在
            if not hasattr(self.master, 'drone_nest_environment_send'):
                print("❌ 缺少 drone_nest_environment_send 方法")
                return False

            if not hasattr(self.master, 'uav_and_nest_send'):
                print("❌ 缺少 uav_and_nest_send 方法")
                return False

            print(f"✅ 机巢模拟器连接成功 (ID={self.system_id})")
            print(f"✅ 自定义消息方法已验证")
            return True

        except Exception as e:
            print(f"❌ 机巢模拟器连接失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def send_heartbeat(self):
        """发送心跳消息"""
        try:
            self.master.heartbeat_send(
                mavutil.mavlink.MAV_TYPE_GENERIC,
                mavutil.mavlink.MAV_AUTOPILOT_INVALID,
                0,  # base_mode
                0,  # custom_mode
                mavutil.mavlink.MAV_STATE_ACTIVE,
                3  # mavlink_version
            )
        except Exception as e:
            print(f"⚠️ 发送心跳失败: {e}")

    def send_drone_nest_environment(self):
        """发送机巢环境监测数据 (ID=12000)"""
        try:
            # 生成随机环境数据
            nest_temperature = self.base_temp + random.uniform(-2, 2)
            wind_direction = random.uniform(0, 360)
            wind_speed = max(0, self.base_wind_speed + random.uniform(-1, 2))
            atmospheric_pressure = self.base_pressure + random.uniform(-0.5, 0.5)
            rainfall = random.uniform(0, 5) if random.random() > 0.7 else 0.0
            ac_temp = random.randint(18, 26)
            gcs_order = random.randint(0, 10)

            # ⭐ 使用生成的方法发送
            self.master.drone_nest_environment_send(
                nest_temperature=nest_temperature,
                wind_direction=wind_direction,
                wind_speed=wind_speed,
                atmospheric_pressure=atmospheric_pressure,
                rainfall=rainfall,
                ac_temp=ac_temp,
                gcs_order=gcs_order
            )
        except Exception as e:
            print(f"⚠️ 发送环境数据失败: {e}")

    def send_uav_and_nest(self):
        """发送无人机与机巢状态 (ID=12002)"""
        try:
            # 模拟UAV状态
            self.rel_alt += random.uniform(-0.5, 0.5)
            self.rel_alt = max(0, min(100, self.rel_alt))

            # 状态位
            door_open = random.choice([0, 1])
            charging = random.choice([0, 1])
            uav_inside = 1 if self.rel_alt < 1.0 else 0

            self.status = (door_open << 0) | (charging << 1) | (uav_inside << 2)

            # ⭐ 使用生成的方法发送
            self.master.uav_and_nest_send(
                rel_alt=self.rel_alt,
                status=self.status
            )
        except Exception as e:
            print(f"⚠️ 发送状态数据失败: {e}")

    def send_sys_status(self):
        """发送系统状态"""
        try:
            self.master.sys_status_send(
                onboard_control_sensors_present=0,
                onboard_control_sensors_enabled=0,
                onboard_control_sensors_health=0,
                load=random.randint(100, 500),
                voltage_battery=48000,
                current_battery=5000,
                battery_remaining=random.randint(50, 100),
                drop_rate_comm=0,
                errors_comm=0,
                errors_count1=0,
                errors_count2=0,
                errors_count3=0,
                errors_count4=0
            )
        except Exception as e:
            print(f"⚠️ 发送系统状态失败: {e}")

    def run(self, update_rate: float = 1.0):
        """运行模拟器"""
        if not self.master:
            print("❌ 请先调用 connect() 方法")
            return

        self.running = True
        print(f"\n{'=' * 70}")
        print(f"🏠 机巢模拟器运行中 (ID={self.system_id}, 端口=8800)")
        print(f"{'=' * 70}")
        print("📡 发送消息:")
        print(f"  • HEARTBEAT")
        print(f"  • DRONE_NEST_ENVIRONMENT (温度/风速/气压等)")
        print(f"  • UAV_AND_NEST (高度/状态)")
        print(f"  • SYS_STATUS")
        print(f"\n⏹️  按 Ctrl+C 停止\n")

        loop_count = 0
        error_count = 0

        try:
            while self.running:
                loop_count += 1

                # 发送消息
                self.send_heartbeat()
                self.send_drone_nest_environment()
                self.send_uav_and_nest()

                if loop_count % 5 == 0:
                    self.send_sys_status()

                # 每10次打印状态
                if loop_count % 10 == 0:
                    door = "🚪🟢" if (self.status & 0x01) else "🚪🔴"
                    charge = "🔋🟢" if (self.status & 0x02) else "🔋🔴"
                    inside = "✈️🏠" if (self.status & 0x04) else "✈️🌤️"

                    print(f"📊 [循环 {loop_count}] "
                          f"温度={self.base_temp:.1f}°C "
                          f"高度={self.rel_alt:.1f}m "
                          f"{door} {charge} {inside}")

                time.sleep(update_rate)

        except KeyboardInterrupt:
            print("\n🛑 收到停止信号...")
        except Exception as e:
            print(f"\n❌ 运行错误: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.stop()

    def stop(self):
        """停止模拟器"""
        self.running = False
        if self.master:
            try:
                self.master.file.close()
            except:
                pass
            self.master = None
        print("✅ 机巢模拟器已停止")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="机巢设备模拟器")
    parser.add_argument('--connection', default='udp:127.0.0.1:8800',
                        help='连接字符串')
    parser.add_argument('--system-id', type=int, default=101,
                        help='系统ID')
    parser.add_argument('--rate', type=float, default=1.0,
                        help='发送间隔(秒)')

    args = parser.parse_args()

    print("=" * 70)
    print("🏠 机巢设备模拟器 - 使用生成的dialect")
    print("=" * 70)
    print(f"配置:")
    print(f"  • 连接: {args.connection}")
    print(f"  • 系统ID: {args.system_id}")
    print(f"  • 发送间隔: {args.rate}秒")
    print("=" * 70)

    simulator = DroneNestSimulator(
        connection_string=args.connection,
        system_id=args.system_id
    )

    if simulator.connect():
        simulator.run(update_rate=args.rate)
    else:
        print("❌ 模拟器启动失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
