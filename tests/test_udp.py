#!/usr/bin/env python3
import time
import socket
from pymavlink import *

class DeviceUdp(object):
    """
    """
    def __init__(self, local_addr, target_addr=None):
        """
        local_port: local port to receive data
        For example, target_addr = ('192.168.4.1', 18750)
        """
        self.dev         = None
        self.local_addr  = local_addr
        self.target_addr = target_addr

        self.dev = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.dev.bind(self.local_addr)

    def write(self, buf):
        send_callback = self.dev.sendto(buf, self.target_addr)
    def read(self, size):
        buf, source_addr = self.dev.recvfrom(size)
        return buf
    def close(self):
        try:
            self.dev.close()
        except Exception as e:
            print(e)



class DeviceUdp(object):
    def __init__(self, local_addr, target_addr=None):
        pass
    def write(self, buf):
        pass
    def read(self, size):
        pass
class MAVAPI(object):
    """
    """
    def __init__(self, local_addr, target_addr):
        # 必要的成员变量
        self.sys_id = 254
        self.cmp_id = 1
        # 实例化UDP底层通信类
        self.dev = DeviceUdp(local_addr, target_addr)
        # 实例化MAVLink通信类
        self.mav = MAVLink(self.dev, self.sys_id, self.cmp_id)

    def th_receive_fun(self):
        """
        一直接收数据并解析
        """
        while True:
            pass
    def th_send_heartbeat_fun(self):
        """
        以一定频率发送心跳包
        """
        while True:
            print("Send Heartbeat")
            time.sleep(1)
    def arm_disarm(self):
        """
        发送解锁上锁指令
        """
    def takeoff(self):
        """
        发送起飞指令
        """
        pass
    def exit(self):
        """
        退出，关闭UDP通信
        """
        self.mav.close()




class MAVAPI(object):
    """
    """
    def __init__(self, local_addr, target_addr):
        # 各类线程实例，并开启线程
        self.th_msg_receive    = threading.Thread(daemon=True, target=self.th_receive_fun)
        self.th_msg_receive.start()
    def th_receive_fun(self):
        """
        线程回调函数：一直接收数据并解析
        """
        while True:
            data = self.dev.read(256)
            if len(data)>0:
                # 收到数据，解析mavlink消息
                try:
                    self.cur_mav_msg = self.mav.parse_char(data)
                except Exception as e:
                    continue
                if isinstance(self.cur_mav_msg, MAVLink_message):
                    pass

                if isinstance(self.cur_mav_msg, MAVLink_heartbeat_message):
                    print(self.cur_mav_msg)
                    print("INFO: sys={}, cmp={}".format(self.cur_mav_msg.get_srcSystem(), self.cur_mav_msg.get_srcComponent()))
                    print("INFO: type={}, autopilot={}".format(self.cur_mav_msg.type, self.cur_mav_msg.autopilot))

                if isinstance(self.cur_mav_msg, MAVLink_attitude_message):
                    print("INFO: roll={:.3f}, pitch={:.3f}, yaw={:.3f}".format(self.cur_mav_msg.roll, self.cur_mav_msg.pitch, self.cur_mav_msg.yaw))
                    self.roll_NED  = self.cur_mav_msg.roll
                    self.pitch_NED = self.cur_mav_msg.pitch
                    self.yaw_NED   = self.cur_mav_msg.yaw

class MAVAPI(object):
    """
    """
    def __init__(self, local_addr, target_addr):
        # 各类线程实例，并开启线程
        self.th_msg_receive    = threading.Thread(daemon=True, target=self.th_receive_fun)
        self.th_send_heartbeat = threading.Thread(daemon=True, target=self.th_send_heartbeat_fun)
        self.th_msg_receive.start()
    def th_send_heartbeat_fun(self):
        """
        线程回调函数：以一定频率发送心跳包
        """
        while True:
            ### send as a onboard computer or GCS
            #msg = MAVLink_heartbeat_message(type=MAV_TYPE_GCS, autopilot=MAV_AUTOPILOT_INVALID, base_mode=0, custom_mode=0,
            #                                system_status=MAV_STATE_ACTIVE, mavlink_version=3)
            ### send as a drone simulator
            msg = MAVLink_heartbeat_message(type=MAV_TYPE_QUADROTOR, autopilot=MAV_AUTOPILOT_PX4, base_mode=MAV_MODE_PREFLIGHT, custom_mode=0x60000,
                                            system_status=MAV_STATE_ACTIVE, mavlink_version=3)

            self.mav.send(msg)
            time.sleep(1)

class MAVAPI(object):
    """
    """
    def __init__(self, local_addr, target_addr):
        # 必要的成员变量
        self.tgt_system_id    = 1
        self.tgt_component_id = 1
    def arm_disarm(self, arm):
        """
        arm:
            - False: disarm
            - True: arm
        """
        arm = 1 if arm else 0
        msg_cmd = MAVLink_command_long_message(self.tgt_system_id, self.tgt_component_id, MAV_CMD_COMPONENT_ARM_DISARM, 0, arm, 0, 0, 0, 0, 0, 0)
        self.mav.send(msg_cmd)


class MAVAPI(object):
    """
    """
    def takeoff_land(self, cmd='takeoff'):
        """
        发送起飞指令，通过MAVLink SET_MODE(#11)消息实现原地起飞
        """
        base_mode   = 129
        if cmd == 'takeoff':
            custom_mode = 0x2040000
        elif cmd == 'land':
            custom_mode = 0x6040000

        msg = MAVLink_set_mode_message(self.tgt_system_id, base_mode=base_mode, custom_mode=custom_mode)
        self.mav.send(msg)





def test_gcs():
    local_addr  = ('', 14540)
    target_addr = ('127.0.0.1', 14550)
    mavapi = MAVAPI(local_addr, target_addr)
if __name__ == '__main__':
    test_gcs()
    while True:
        time.sleep(1)
