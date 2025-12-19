import os
import configparser
from dataclasses import dataclass, field
from typing import Dict, Any

# 配置文件路径
CONFIG_PATH = os.getenv("CONFIG_PATH", "config.ini")



@dataclass
class UDPConfig:
    """UDP 连接配置"""
    host: str = '10.0.105.137'
    port: int = 8554
    source_host: str = '0.0.0.0'
    source_port: int = 14550
    buffer_size: int = 1024
    timeout: float = 5.0
    enable_broadcast: bool = False
    validate_source: bool = False

@dataclass
class TCPDroneConfig:
    """TCP 无人机连接配置"""
    host: str = '192.168.1.200'
    port: int = 5762
    timeout: int = 30

@dataclass
class TCPNestConfig:
    """TCP 机巢连接配置"""
    host: str = '192.168.1.200'
    port: int = 8601
    timeout: int = 10

@dataclass
class SerialPortConfig:
    """串口连接配置"""
    com: str = 'COM9'
    baudrate: int = 57600
    buffer_size: int = 1024
    timeout: float = 5.0
    enable_broadcast: bool = False
    validate_source: bool = False

@dataclass
class MQTTConfig:
    """MQTT 连接配置"""
    broker: str = 'localhost'
    port: int = 1883
    access_token: str = 'YOUR_THINGSBOARD_ACCESS_TOKEN'
    client_id: str = 'backend_service'
    keepalive: int = 60
    clean_session: bool = True
    qos: int = 1
    retain: bool = False
    reconnect_delay: int = 5
    max_reconnect_attempts: int = 10

# 日志配置
@dataclass
class LoggingConfig:
    level: str = "INFO"
    dir: str = "logs"
    max_bytes: int = 10485760
    backup_count: int = 5
    enable_console: bool = True
    enable_file: bool = True
    enable_color: bool = True


# MAVLink配置
@dataclass
class MAVLinkConfig:
    system_id: int = 1
    component_id: int = 1
    enabled_messages: str = "HEARTBEAT,ATTITUDE,GLOBAL_POSITION_INT,GPS_RAW_INT,BATTERY_STATUS,SYS_STATUS"
    coordinate_precision: int = 7
    altitude_unit: str = "meters"
    speed_unit: str = "mps"


# 服务配置
@dataclass
class ServiceConfig:
    name: str = "BackendService"
    version: str = "1.0.0"
    max_concurrent_connections: int = 100
    message_queue_size: int = 1000
    worker_threads: int = 4
    enable_health_check: bool = True
    health_check_interval: int = 30
    enable_metrics: bool = True
    metrics_port: int = 8080


# 主配置类
@dataclass
class Config:
    udp: UDPConfig                = field(default_factory=UDPConfig)
    tcp_drone :TCPDroneConfig     = field(default_factory=TCPDroneConfig)
    tcp_nest: TCPNestConfig       = field(default_factory=TCPNestConfig)
    serial_port: SerialPortConfig = field(default_factory=SerialPortConfig)
    mqtt: MQTTConfig              = field(default_factory=MQTTConfig)
    logging: LoggingConfig        = field(default_factory=LoggingConfig)
    mavlink: MAVLinkConfig        = field(default_factory=MAVLinkConfig)
    service: ServiceConfig        = field(default_factory=ServiceConfig)


# 加载配置
def load_config(config_file: str = "config.ini") -> Config:
    config_parser = configparser.ConfigParser()
    config_parser.read(config_file)

    udp = UDPConfig(
        host=config_parser['UDP'].get('host'),
        port=config_parser['UDP'].getint('port'),
        source_host=config_parser['UDP'].get('source_host'),
        source_port=config_parser['UDP'].getint('source_port'),
        buffer_size=config_parser['UDP'].getint('buffer_size'),
        timeout=config_parser['UDP'].getfloat('timeout'),
        enable_broadcast=config_parser['UDP'].getboolean('enable_broadcast'),
        validate_source=config_parser['UDP'].getboolean('validate_source')
    )

    # --- TCP Drone 配置 ---
    tcp_drone = TCPDroneConfig(
        host=config_parser['TCP_DRONE'].get('host'),
        port=config_parser['TCP_DRONE'].getint('port'),
        timeout=config_parser['TCP_DRONE'].getint('timeout'),
    )

    # --- TCP Nest 配置 ---
    tcp_nest = TCPNestConfig(
        host=config_parser['TCP_NEST'].get('host'),
        port=config_parser['TCP_NEST'].getint('port'),
        timeout=config_parser['TCP_NEST'].getint('timeout'),
    )

    # --- Serial Port 配置 ---
    serial_port = SerialPortConfig(
        com=config_parser['SERIAL_PORT'].get('com'),
        baudrate=config_parser['SERIAL_PORT'].getint('baudrate'),
        buffer_size=config_parser['SERIAL_PORT'].getint('buffer_size'),
        timeout=config_parser['SERIAL_PORT'].getfloat('timeout'),
        enable_broadcast=config_parser['SERIAL_PORT'].getboolean('enable_broadcast'),
        validate_source=config_parser['SERIAL_PORT'].getboolean('validate_source')
    )


    # --- MQTT 配置 ---
    mqtt = MQTTConfig(
        broker=config_parser['MQTT'].get('broker'),
        port=config_parser['MQTT'].getint('port'),
        access_token=os.getenv("MQTT_ACCESS_TOKEN") or config_parser['MQTT'].get('access_token'),  # 敏感信息优先用环境变量
        client_id=config_parser['MQTT'].get('client_id'),
        keepalive=config_parser['MQTT'].getint('keepalive'),
        clean_session=config_parser['MQTT'].getboolean('clean_session'),
        qos=config_parser['MQTT'].getint('qos'),
        retain=config_parser['MQTT'].getboolean('retain'),
        reconnect_delay=config_parser['MQTT'].getint('reconnect_delay'),
        max_reconnect_attempts=config_parser['MQTT'].getint('max_reconnect_attempts')
    )

    # 日志配置
    logging = LoggingConfig(
        level=config_parser['LOGGING'].get('level', 'INFO'),
        dir=config_parser['LOGGING'].get('dir', 'logs'),
        max_bytes=int(config_parser['LOGGING'].get('max_bytes', 10485760)),
        backup_count=int(config_parser['LOGGING'].get('backup_count', 5)),
        enable_console=config_parser['LOGGING'].getboolean('enable_console', True),
        enable_file=config_parser['LOGGING'].getboolean('enable_file', True),
        enable_color=config_parser['LOGGING'].getboolean('enable_color', True)
    )

    # MAVLink配置
    mavlink = MAVLinkConfig(
        system_id=int(config_parser['MAVLINK'].get('system_id', 1)),
        component_id=int(config_parser['MAVLINK'].get('component_id', 1)),
        enabled_messages=config_parser['MAVLINK'].get('enabled_messages',
                                                      "HEARTBEAT,ATTITUDE,GLOBAL_POSITION_INT,GPS_RAW_INT,BATTERY_STATUS,SYS_STATUS"),
        coordinate_precision=int(config_parser['MAVLINK'].get('coordinate_precision', 7)),
        altitude_unit=config_parser['MAVLINK'].get('altitude_unit', 'meters'),
        speed_unit=config_parser['MAVLINK'].get('speed_unit', 'mps')
    )

    # 服务配置
    service = ServiceConfig(
        name=config_parser['SERVICE'].get('name', 'BackendService'),
        version=config_parser['SERVICE'].get('version', '1.0.0'),
        max_concurrent_connections=int(config_parser['SERVICE'].get('max_concurrent_connections', 100)),
        message_queue_size=int(config_parser['SERVICE'].get('message_queue_size', 1000)),
        worker_threads=int(config_parser['SERVICE'].get('worker_threads', 4)),
        enable_health_check=config_parser['SERVICE'].getboolean('enable_health_check', True),
        health_check_interval=int(config_parser['SERVICE'].get('health_check_interval', 30)),
        enable_metrics=config_parser['SERVICE'].getboolean('enable_metrics', True),
        metrics_port=int(config_parser['SERVICE'].get('metrics_port', 8080))
    )


    return Config(
        udp = udp,
        tcp_drone = tcp_drone,
        tcp_nest = tcp_nest,
        serial_port = serial_port,
        mqtt = mqtt,
        logging=logging,
        mavlink=mavlink,
        service=service
    )



def _load_config_file(self, configkey: str) -> bool:
        try:
            #获取配置文件路径
            from pathlib import Path
            import configparser

            project_root = Path(__file__).parent.parent
            config_file = project_root / 'configfile' / 'config.ini'

            if not config_file.exists():
                print(f"[Connection] ❌ 配置文件路径不存在: {config_file}")
                return False

            if not config_file.is_file():
                print(f"[Connection] ❌ 配置路径不是文件: {config_file}")
                return False

            if config_file.stat().st_size == 0:
                print(f"[Connection] ❌ 配置文件为空: {config_file}")
                return False

            config = configparser.ConfigParser()
            config.read(config_file)

            if configkey not in config:
                print(f"[Connection] ❌ 配置文件的键值不存在: {configkey}")
                return False

            self.connection_config = config[configkey]
            print(self.connection_config)
            return True

        except ImportError as e:
            print(f"[Connection] ❌ 无法导入 configparser 模块: {e}")
            return False
        except PermissionError as e:
            print(f"[Connection] ❌ 无权限读取配置文件: {e}")
            return False
        except Exception as e:
            print(f"[Connection] ❌ 加载配置文件时发生未知错误: {e}")
            import traceback
            traceback.print_exc()
            return False


def get_config_file() -> str:
    from pathlib import Path

    project_root = Path(__file__).parent.parent
    config_file = project_root / 'configfile' / 'config.ini'

    if not config_file.exists():
        print(f"[Connection] ❌ 配置文件路径不存在: {config_file}")
        return ""  # 返回空字符串而不是str类型

    if not config_file.is_file():
        print(f"[Connection] ❌ 配置路径不是文件: {config_file}")
        return ""

    if config_file.stat().st_size == 0:
        print(f"[Connection] ❌ 配置文件为空: {config_file}")
        return ""

    return str(config_file)  # 明确转换为字符串

#配置全局实例
CONFIG_PATH = get_config_file()
config_instance = load_config(CONFIG_PATH)


# 导出全局配置
def get_config() -> Config:
    global config_instance

    if config_instance is None:
        config_instance = load_config()

    return config_instance


def get_udp_config() -> UDPConfig:
    """获取UDP配置"""
    return get_config().udp

def get_tcp_drone_config() -> UDPConfig:
    """获取UDP配置"""
    return get_config().tcp_drone

def get_tcp_nest_config() -> UDPConfig:
    """获取UDP配置"""
    return get_config().tcp_nest

def get_serial_port_config() -> SerialPortConfig:
    return get_config().serial_port

def get_mqtt_config() -> MQTTConfig:
    """获取MQTT配置"""
    return get_config().mqtt

def get_logging_config() -> LoggingConfig:
    """获取日志配置"""
    return get_config().logging

def get_mavlink_config() -> MAVLinkConfig:
    """获取Mavlink配置"""
    return get_config().mavlink

def get_service_config() -> ServiceConfig:
    """获取服务配置"""
    return get_config().service


if __name__ == "__main__":
    # 使用 pathlib 模块
    print(CONFIG_PATH)
    print(get_tcp_nest_config())
