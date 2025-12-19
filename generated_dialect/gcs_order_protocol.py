# gcs_order_protocol.py
"""
机巢 GCS Order 协议解析模块
处理 uint32_t gcs_order 字段的位域编码/解码
"""

from enum import IntEnum
from typing import Dict, List, Tuple
from dataclasses import dataclass


# ==================== 地面站 → 机巢主控（命令位） ====================
class GCSCommand(IntEnum):
    """
    地面站命令位定义

    ⚠️ 重要：位0为协议有效性标志位，必须始终置1
    """
    PROTOCOL_VALID = 0  # 🔥 位0：协议有效性标志（必须始终为1）
    TAKEOFF_OPEN = 1  # 开盖命令（起飞命令）
    MANUAL_OPEN = 2  # 手动开盖
    MANUAL_CLOSE = 3  # 手动关盖
    MANUAL_CHARGE = 4  # 手动充电
    MANUAL_POWER_OFF = 5  # 手动下电
    MANUAL_ESTOP = 6  # 手动急停
    MANUAL_INIT = 7  # 手动设备初始化（归中）
    ABORT_TAKEOFF = 8  # 手动终止起飞
    ABORT_LANDING = 9  # 手动终止降落


# ==================== 机巢主控 → 地面站（状态位） ====================
class DoorState(IntEnum):
    """舱门状态（位0-2的组合值）"""
    OPEN = 0b011    # 3: 位2-1-0 = 011
    CLOSED = 0b101  # 5: 位2-1-0 = 101
    MIDDLE = 0b111  # 7: 位2-1-0 = 111


class NestStatusBit:
    """机巢状态位定义（使用类常量而非枚举）"""
    DOOR_STATE_START = 0  # 舱门状态起始位
    DOOR_STATE_WIDTH = 2  # 舱门状态宽度（2位）
    RESERVED = 2  # 位2：保留
    HOMING_STATE = 3  # 位3：归中状态（夹持状态）
    CHARGING_STATE = 4  # 位4：充电状态
    ESTOP_STATE = 5  # 位5：急停状态
    PLC_READY = 6  # 位6：PLC备飞状态
    ALLOW_TAKEOFF = 7  # 位7：允许起飞
    TAKEOFF_IN_PROGRESS = 8  # 位8：起飞流程执行中
    LANDING_IN_PROGRESS = 9  # 位9：降落流程执行中


# ==================== 工具类 ====================
@dataclass
class GCSOrderDecoded:
    """GCS Order 解码结果"""
    raw_value: int
    is_valid: bool = None  # 🔥 新增：协议有效性标志
    commands: List[str] = None  # 地面站命令列表
    door_state: str = None  # 舱门状态
    homing: bool = None
    charging: bool = None
    estop: bool = None
    plc_ready: bool = None
    allow_takeoff: bool = None
    takeoff_in_progress: bool = None
    landing_in_progress: bool = None

    def __post_init__(self):
        if self.commands is None:
            self.commands = []

    def __str__(self) -> str:
        """格式化输出"""
        lines = [f"📊 GCS Order 解析 (0x{self.raw_value:08X})"]

        # 🔥 显示协议有效性
        if self.is_valid is not None:
            status = "✅ 有效" if self.is_valid else "❌ 无效"
            lines.append(f"  🔐 协议状态: {status}")

        if self.commands:
            lines.append(f"  📤 地面站命令: {', '.join(self.commands)}")

        if self.door_state is not None:
            lines.append(f"  🚪 舱门状态: {self.door_state}")
        if self.homing is not None:
            lines.append(f"  🎯 归中状态: {'✅ 已归中' if self.homing else '❌ 未归中'}")
        if self.charging is not None:
            lines.append(f"  🔋 充电状态: {'⚡ 充电中' if self.charging else '⏸️ 未充电'}")
        if self.estop is not None:
            lines.append(f"  🚨 急停状态: {'🛑 急停中' if self.estop else '✅ 正常'}")
        if self.plc_ready is not None:
            lines.append(f"  🛫 PLC备飞: {'✅ 就绪' if self.plc_ready else '❌ 未就绪'}")
        if self.allow_takeoff is not None:
            lines.append(f"  🚀 允许起飞: {'✅ 允许' if self.allow_takeoff else '❌ 不允许'}")
        if self.takeoff_in_progress is not None:
            lines.append(f"  🛫 起飞流程: {'▶️ 执行中' if self.takeoff_in_progress else '⏸️ 未执行'}")
        if self.landing_in_progress is not None:
            lines.append(f"  🛬 降落流程: {'▶️ 执行中' if self.landing_in_progress else '⏸️ 未执行'}")

        return "\n".join(lines)


class GCSOrderCodec:
    """GCS Order 编码/解码器"""

    @staticmethod
    def decode_gcs_commands(gcs_order: int) -> Tuple[bool, List[str]]:
        """
        解码地面站命令（验证协议有效性）

        Args:
            gcs_order: uint32_t 值

        Returns:
            (is_valid, commands):
                - is_valid: 协议是否有效（位0是否为1）
                - commands: 命令名称列表
        """
        # 🔥 验证协议有效性（检查位0）
        is_valid = bool((gcs_order >> GCSCommand.PROTOCOL_VALID) & 1)

        commands = []
        for cmd in GCSCommand:
            # 跳过 PROTOCOL_VALID 本身
            if cmd == GCSCommand.PROTOCOL_VALID:
                continue

            # 检查对应位是否置1
            if (gcs_order >> cmd) & 1:
                commands.append(cmd.name)

        return is_valid, commands

    @staticmethod
    def decode_nest_status(gcs_order: int) -> GCSOrderDecoded:
        """解码机巢状态"""
        result = GCSOrderDecoded(raw_value=gcs_order)

        # ⚠️ 关键修改：提取低3位（位0-2），匹配3/5/7
        door_value = gcs_order & 0b111

        if door_value == DoorState.OPEN:  # 3 = 0b011
            result.door_state = "打开"
        elif door_value == DoorState.CLOSED:  # 5 = 0b101
            result.door_state = "关闭"
        elif door_value == DoorState.MIDDLE:  # 7 = 0b111
            result.door_state = "中间状态"
        else:
            result.door_state = f"未知({door_value})"

        # 解析其他状态位（位3-9）
        result.homing = bool((gcs_order >> 3) & 1)
        result.charging = bool((gcs_order >> 4) & 1)
        result.estop = bool((gcs_order >> 5) & 1)
        result.plc_ready = bool((gcs_order >> 6) & 1)
        result.allow_takeoff = bool((gcs_order >> 7) & 1)
        result.takeoff_in_progress = bool((gcs_order >> 8) & 1)
        result.landing_in_progress = bool((gcs_order >> 9) & 1)

        return result

    @staticmethod
    def encode_gcs_command(*commands: GCSCommand) -> int:
        """
        编码地面站命令

        ⚠️ 自动设置位0（PROTOCOL_VALID）为1，确保协议有效性

        Args:
            *commands: GCSCommand 枚举值（不包括 PROTOCOL_VALID）

        Returns:
            uint32_t 值（位0必为1）

        Example:
            >>> GCSOrderCodec.encode_gcs_command(GCSCommand.TAKEOFF_OPEN, GCSCommand.MANUAL_CHARGE)
            >>> 0x00000013  # 位0、位1、位4置1
        """
        # 🔥 强制设置位0为1（协议有效性标志）
        gcs_order = 1 << GCSCommand.PROTOCOL_VALID

        for cmd in commands:
            # 跳过 PROTOCOL_VALID，避免重复设置
            if cmd == GCSCommand.PROTOCOL_VALID:
                continue
            gcs_order |= (1 << cmd)

        return gcs_order

    @staticmethod
    def encode_nest_status(
            door_state: DoorState,
            homing: bool = False,
            charging: bool = False,
            estop: bool = False,
            plc_ready: bool = False,
            allow_takeoff: bool = False,
            takeoff_in_progress: bool = False,
            landing_in_progress: bool = False
    ) -> int:
        """编码机巢状态"""
        # ⚠️ 关键修改：舱门状态使用低3位（位0-2）
        gcs_order = int(door_state) & 0b111  # 保留低3位

        # 设置其他状态位（从位3开始）
        if homing:
            gcs_order |= (1 << 3)
        if charging:
            gcs_order |= (1 << 4)
        if estop:
            gcs_order |= (1 << 5)
        if plc_ready:
            gcs_order |= (1 << 6)
        if allow_takeoff:
            gcs_order |= (1 << 7)
        if takeoff_in_progress:
            gcs_order |= (1 << 8)
        if landing_in_progress:
            gcs_order |= (1 << 9)

        return gcs_order


# ==================== 测试代码 ====================
if __name__ == "__main__":
    codec = GCSOrderCodec()

    print("=" * 60)
    print("测试1：地面站命令编码")
    print("=" * 60)

    # 编码：开盖命令 + 手动充电
    cmd_value = codec.encode_gcs_command(
        GCSCommand.TAKEOFF_OPEN,
        GCSCommand.MANUAL_CHARGE
    )
    print(f"命令值: 0x{cmd_value:08X} (二进制: {cmd_value:032b})")

    # 解码验证
    decoded_cmds = codec.decode_gcs_commands(cmd_value)
    print(f"解码结果: {decoded_cmds}")

    print("\n" + "=" * 60)
    print("测试2：机巢状态编码")
    print("=" * 60)

    # 编码：舱门打开 + 允许起飞 + PLC就绪
    status_value = codec.encode_nest_status(
        door_state=DoorState.OPEN,
        plc_ready=True,
        allow_takeoff=True
    )
    print(f"状态值: 0x{status_value:08X} (二进制: {status_value:032b})")
    print(f"期望舱门值: {DoorState.OPEN} (0b{DoorState.OPEN:04b})")

    # 解码验证
    decoded_status = codec.decode_nest_status(status_value)
    print(decoded_status)

    print("\n" + "=" * 60)
    print("测试3：舱门状态验证")
    print("=" * 60)

    for state in [DoorState.OPEN, DoorState.CLOSED, DoorState.MIDDLE]:
        encoded = codec.encode_nest_status(door_state=state)
        decoded = codec.decode_nest_status(encoded)
        print(f"  {state.name}: 编码值={encoded} (0b{encoded:04b}), 解码={decoded.door_state}")

    print("\n" + "=" * 60)
    print("测试4：复杂场景")
    print("=" * 60)

    # 场景：起飞流程中 + 舱门打开 + 充电 + 归中
    complex_status = codec.encode_nest_status(
        door_state=DoorState.OPEN,
        homing=True,
        charging=True,
        plc_ready=True,
        allow_takeoff=True,
        takeoff_in_progress=True
    )
    print(f"状态值: 0x{complex_status:08X}")
    decoded_complex = codec.decode_nest_status(complex_status)
    print(decoded_complex)
