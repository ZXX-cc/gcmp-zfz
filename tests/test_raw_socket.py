from pymavlink import mavutil
import threading
import time


class MAVLinkBridge:
    def __init__(self):
        # 接收飞控数据（8602端口）
        self.receiver = mavutil.mavlink_connection('udpin:0.0.0.0:8602')
        # 发送命令到飞控（8601端口，假设飞控监听这个）
        self.sender = mavutil.mavlink_connection('udpout:192.168.1.200:8602')

        self.target_system = 0
        self.target_component = 0

    def receive_loop(self):
        """接收线程"""
        print("📡 接收线程启动，监听 8602...")
        while True:
            msg = self.receiver.recv_match(blocking=True, timeout=1)
            if msg:
                msg_type = msg.get_type()

                # 记录目标系统ID
                if msg_type == 'HEARTBEAT':
                    self.target_system = msg.get_srcSystem()
                    self.target_component = msg.get_srcComponent()
                    print(f"💓 心跳: system={self.target_system}, component={self.target_component}")

                # 显示其他消息
                elif msg_type in ['WIND', 'HWSTATUS', 'SYSTEM_TIME']:
                    print(f"📩 {msg_type}: {msg.to_dict()}")

    def send_heartbeat(self):
        """发送心跳到飞控"""
        if self.target_system == 0:
            print("⚠️  尚未收到飞控心跳，无法确定目标系统")
            return

        self.sender.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_GCS,
            mavutil.mavlink.MAV_AUTOPILOT_INVALID,
            0, 0, 0
        )
        print(f"💌 发送心跳到 system {self.target_system}")

    def run(self):
        # 启动接收线程
        recv_thread = threading.Thread(target=self.receive_loop, daemon=True)
        recv_thread.start()

        # 主线程发送心跳
        print("🚀 MAVLink桥接启动")
        while True:
            self.send_heartbeat()
            time.sleep(1)


if __name__ == "__main__":
    bridge = MAVLinkBridge()
    bridge.run()
