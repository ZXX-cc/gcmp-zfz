# test_protocol.py
import struct
from generated_dialect.gcs_order_protocol import GCSOrderCodec, DoorState


# 模拟打包MAVLink消息
def pack_drone_nest_msg():
    # 按照 <IfffffH 格式打包
    gcs_order = GCSOrderCodec.encode_nest_status(
        door_state=DoorState.OPEN,
        plc_ready=True,
        allow_takeoff=True
    )

    payload = struct.pack(
        '<IfffffH',
        gcs_order,  # uint32_t
        25.5,  # nest_temperature
        180.0,  # wind_direction
        5.2,  # wind_speed
        101.3,  # atmospheric_pressure
        0.5,  # rainfall
        22  # ac_temp (uint16_t)
    )

    print(f"Payload size: {len(payload)} bytes")
    print(f"Payload hex: {payload.hex()}")

    # 解包验证
    unpacked = struct.unpack('<IfffffH', payload)
    print(f"\n解包结果:")
    print(f"  gcs_order: 0x{unpacked[0]:08X}")
    print(f"  nest_temperature: {unpacked[1]}")
    print(f"  ac_temp: {unpacked[6]}")

    # 解析gcs_order
    decoded = GCSOrderCodec.decode_nest_status(unpacked[0])
    print(f"\n{decoded}")


if __name__ == "__main__":
    pack_drone_nest_msg()
