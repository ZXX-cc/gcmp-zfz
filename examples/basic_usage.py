"""
基本使用示例
"""
import time
from core.connection import MAVLinkConnection
from core.message_dispatcher import MessageDispatcher
from modules.base_module import BaseModule


class SimpleHeartbeatMonitor(BaseModule):
    """简单的心跳监控模块"""

    def __init__(self):
        super().__init__("SimpleHeartbeat")
        self.heartbeat_count = 0

    def on_message(self, message):
        """推送机制：实时接收心跳"""
        if message.msg_type == 'HEARTBEAT':
            self.heartbeat_count += 1
            self.log(f"收到系统 {message.sysid} 心跳 #{self.heartbeat_count}")


class SimpleAttitudeLogger(BaseModule):
    """简单的姿态日志模块"""

    def __init__(self):
        super().__init__("SimpleAttitude")
        self.log_interval = 1.0
        self.last_log_time = 0

    def idle_task(self, dispatcher):
        """拉取机制：定期查询姿态"""
        current_time = time.time()

        if current_time - self.last_log_time >= self.log_interval:
            attitude = dispatcher.get_message('ATTITUDE')
            if attitude:
                msg = attitude.msg
                self.log(f"姿态: roll={msg.roll:.2f}, "
                         f"pitch={msg.pitch:.2f}, yaw={msg.yaw:.2f}")
            self.last_log_time = current_time


def main():
    # 1. 创建连接
    connection = MAVLinkConnection('udp:127.0.0.1:5760')
    if not connection.connect():
        print("连接失败!")
        return

    # 2. 创建分发器
    dispatcher = MessageDispatcher(connection)

    # 3. 创建并注册模块
    heartbeat_monitor = SimpleHeartbeatMonitor()
    attitude_logger = SimpleAttitudeLogger()

    # 注册推送机制
    dispatcher.register_hook('HEARTBEAT', heartbeat_monitor)

    # 注册拉取机制
    dispatcher.add_module(attitude_logger)

    # 4. 启动框架
    dispatcher.start()

    try:
        print("\n运行中... 按Ctrl+C停止\n")
        while True:
            time.sleep(5)
            # 打印统计信息
            stats = dispatcher.get_statistics()
            print(f"\n统计: 运行时间={stats['runtime']:.1f}s, "
                  f"消息数={stats['message_count']}, "
                  f"消息速率={stats['message_rate']:.1f}/s\n")

    except KeyboardInterrupt:
        print("\n停止中...")

    finally:
        dispatcher.stop()
        connection.disconnect()


if __name__ == "__main__":
    main()
