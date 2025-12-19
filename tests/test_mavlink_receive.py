"""
使用自定义dialect接收机巢数据
tests/test_mavlink_receive.py
"""
import sys
import os

# 添加dialect路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dialect_path = os.path.join(project_root, 'generated_dialect')

if dialect_path not in sys.path:
    sys.path.insert(0, dialect_path)

os.environ['MAVLINK20'] = '1'

try:
    import drone_nest
    print("✅ 已加载自定义dialect")
except ImportError as e:
    print(f"❌ 无法加载dialect: {e}")
    sys.exit(1)

import socket
import time

# 创建TCP连接
print("🔌 连接到模拟器...")
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect(('127.0.0.1', 9980))
print("✅ TCP连接已建立")

# 创建file对象
file = sock.makefile('rwb', buffering=0)

# 使用自定义dialect的MAVLink类
mav = drone_nest.MAVLink(file)
print("✅ 使用自定义dialect包装连接")

print("📡 开始接收消息...\n")

msg_count = 0
timeout_count = 0
max_timeout = 10

try:
    while timeout_count < max_timeout:
        # ⭐ 使用 parse_char 方法逐字节解析
        try:
            # 设置socket为非阻塞，实现超时
            sock.settimeout(1.0)

            # 读取数据
            data = sock.recv(4096)

            if not data:
                timeout_count += 1
                print(f"⏳ 等待消息... ({timeout_count}/{max_timeout})")
                continue

            # 逐字节解析
            for byte in data:
                msg = mav.parse_char(bytes([byte]))

                if msg:
                    msg_count += 1
                    timeout_count = 0

                    msg_type = msg.get_type()
                    msg_id = msg.get_msgId()

                    print(f"[{msg_count}] 收到消息:")
                    print(f"  • 类型: {msg_type}")
                    print(f"  • ID: {msg_id}")
                    print(f"  • 源系统: {msg.get_srcSystem()}")

                    # 显示详细内容
                    if msg_id == 12000:  # DRONE_NEST_ENVIRONMENT
                        print(f"  • 🌡️  温度: {msg.nest_temperature:.1f}°C")
                        print(f"  • 💨 风速: {msg.wind_speed:.1f}m/s")
                        print(f"  • 🧭 风向: {msg.wind_direction:.1f}°")
                        print(f"  • 📊 气压: {msg.atmospheric_pressure:.2f}kPa")
                        print(f"  • 🌧️  降雨: {msg.rainfall:.1f}mm/h")
                        print(f"  • ❄️  空调: {msg.ac_temp}°C")
                    elif msg_id == 12002:  # UAV_AND_NEST
                        print(f"  • ✈️  高度: {msg.rel_alt:.1f}m")
                        print(f"  • 📍 状态: {msg.status} ({bin(msg.status)})")
                        door = "🚪开" if (msg.status & 0x01) else "🚪关"
                        charge = "🔋充电" if (msg.status & 0x02) else "🔋断开"
                        inside = "✈️在内" if (msg.status & 0x04) else "✈️在外"
                        print(f"       {door} {charge} {inside}")

                    print()

                    if msg_count >= 10:
                        break

            if msg_count >= 10:
                break

        except socket.timeout:
            timeout_count += 1
            print(f"⏳ 等待消息... ({timeout_count}/{max_timeout})")

except KeyboardInterrupt:
    print("\n🛑 停止")
finally:
    try:
        file.close()
        sock.close()
    except:
        pass

print(f"\n✅ 测试完成，共收到 {msg_count} 条消息")
