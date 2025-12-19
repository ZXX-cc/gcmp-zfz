"""
测试任务查询API接口
"""
import asyncio
import httpx
from uuid import uuid4
from database.connection import AsyncSessionLocal, close_database
from database.mission_db import MissionDB
from database.waypoint_db import WaypointDB
from database.schemas import MissionCreate, WaypointCreate


async def create_test_data():
    """创建测试数据"""
    print("=" * 70)
    print("【创建测试数据】")
    print("=" * 70)

    async with AsyncSessionLocal() as session:
        device_id = uuid4()

        # 创建一个测试任务
        mission = await MissionDB.create_mission(session, MissionCreate(
            name="API测试任务",
            device_id=device_id,
            status="draft",
            execution_conditions={
                "flight_speed": 15,
                "altitude": 100,
                "photo_interval": 5
            }
        ))

        print(f"✓ 创建任务: {mission.name}")
        print(f"  任务ID: {mission.id}")
        print(f"  设备ID: {device_id}")

        # 创建5个航点
        waypoints = [
            WaypointCreate(
                mission_id=mission.id,
                sequence=i,
                command=16,
                frame=3,
                latitude=31.2304 + i * 0.001,
                longitude=121.4737 + i * 0.001,
                altitude=100.0 + i * 10,
                action_type="waypoint",
                flight_speed=15.0,
                photo_interval=5
            )
            for i in range(1, 6)
        ]

        created_waypoints = await WaypointDB.batch_create_waypoints_for_mission(
            session, mission.id, waypoints
        )

        print(f"✓ 创建了 {len(created_waypoints)} 个航点")

        return mission.id, device_id


async def test_api_endpoints(mission_id, device_id):
    """测试API接口"""
    print("\n" + "=" * 70)
    print("【测试API接口】")
    print("=" * 70)

    base_url = "http://localhost:8000/api/mission"

    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. 测试查询任务列表（不包含航点）
        print("\n1️⃣ 测试：GET /list (include_waypoints=false)")
        print("-" * 70)

        response = await client.get(
            f"{base_url}/list",
            params={
                "device_id": str(device_id),
                "include_waypoints": False
            }
        )

        print(f"状态码: {response.status_code}")
        data = response.json()
        print(f"响应数据:")
        print(f"  success: {data.get('success')}")
        print(f"  message: {data.get('message')}")
        print(f"  任务数量: {len(data.get('data', {}).get('missions', []))}")

        if data.get('data', {}).get('missions'):
            mission = data['data']['missions'][0]
            print(f"\n第一个任务的数据结构:")
            for key, value in mission.items():
                print(f"  {key}: {value}")

        # 2. 测试查询任务列表（包含航点）
        print("\n2️⃣ 测试：GET /list (include_waypoints=true)")
        print("-" * 70)

        response = await client.get(
            f"{base_url}/list",
            params={
                "device_id": str(device_id),
                "include_waypoints": True
            }
        )

        print(f"状态码: {response.status_code}")
        data = response.json()
        print(f"响应数据:")
        print(f"  success: {data.get('success')}")
        print(f"  message: {data.get('message')}")

        if data.get('data', {}).get('missions'):
            mission = data['data']['missions'][0]
            print(f"\n任务详情:")
            print(f"  任务名称: {mission.get('name')}")
            print(f"  航点数量: {mission.get('waypoint_count')}")
            print(f"  是否包含waypoints字段: {'waypoints' in mission}")

            if 'waypoints' in mission:
                waypoints = mission['waypoints']
                print(f"  waypoints数组长度: {len(waypoints)}")

                if waypoints:
                    print(f"\n第一个航点的数据:")
                    for key, value in waypoints[0].items():
                        print(f"    {key}: {value}")
            else:
                print(f"  ❌ 警告：waypoints字段不存在！")

        # 3. 测试查询任务详情
        print("\n3️⃣ 测试：GET /detail/{mission_id}")
        print("-" * 70)

        response = await client.get(f"{base_url}/detail/{mission_id}")

        print(f"状态码: {response.status_code}")
        data = response.json()
        print(f"响应数据:")
        print(f"  success: {data.get('success')}")
        print(f"  message: {data.get('message')}")

        if data.get('data'):
            mission_detail = data['data']
            print(f"\n任务详情:")
            print(f"  任务ID: {mission_detail.get('id')}")
            print(f"  任务名称: {mission_detail.get('name')}")
            print(f"  航点数量: {mission_detail.get('waypoint_count')}")
            print(f"  是否包含waypoints字段: {'waypoints' in mission_detail}")

            if 'waypoints' in mission_detail:
                waypoints = mission_detail['waypoints']
                print(f"  waypoints数组长度: {len(waypoints)}")

                if waypoints:
                    print(f"\n所有航点:")
                    for wp in waypoints:
                        print(f"    序号{wp.get('sequence')}: "
                              f"({wp.get('latitude'):.6f}, {wp.get('longitude'):.6f}) "
                              f"高度{wp.get('altitude')}m")
            else:
                print(f"  ❌ 警告：waypoints字段不存在！")


async def cleanup_test_data(mission_id):
    """清理测试数据"""
    print("\n" + "=" * 70)
    print("【清理测试数据】")
    print("=" * 70)

    async with AsyncSessionLocal() as session:
        success = await MissionDB.delete_mission(session, mission_id)
        if success:
            print(f"✓ 已删除测试任务: {mission_id}")
        else:
            print(f"❌ 删除失败")


async def main():
    """主函数"""
    mission_id = None

    try:
        # 创建测试数据
        mission_id, device_id = await create_test_data()

        # 等待一下确保数据已提交
        await asyncio.sleep(0.5)

        # 测试API
        await test_api_endpoints(mission_id, device_id)

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 清理测试数据
        if mission_id:
            await cleanup_test_data(mission_id)

        await close_database()

        print("\n" + "=" * 70)
        print("✓ 测试完成!")
        print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
