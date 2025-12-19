"""
测试任务和航点的批量操作
"""
import asyncio
from uuid import uuid4
from database.connection import close_db, AsyncSessionLocal
from database.mission_db import MissionDB
from database.waypoint_db import WaypointDB
from database.schemas import MissionCreate, WaypointCreate


async def test_batch_waypoints_for_mission():
    """测试批量为任务创建和管理航点"""
    print("=" * 70)
    print("【测试任务的批量航点操作】")
    print("=" * 70)

    async with AsyncSessionLocal() as session:
        device_id = uuid4()

        # 1. 创建一个任务
        print("\n1. 创建任务...")
        mission = await MissionDB.create_mission(session, MissionCreate(
            name="巡检任务A",
            device_id=device_id,
            status="draft",
            execution_conditions={"weather": "sunny", "wind_speed": 5}
        ))
        print(f"✓ 任务创建成功: {mission.id}")
        print(f"  名称: {mission.name}")

        # 2. 批量为任务创建航点
        print("\n2. 批量为任务创建航点（6个航点）...")
        waypoints_data = [
            WaypointCreate(
                mission_id=mission.id,
                sequence=i,
                command=16,
                frame=3,
                latitude=31.2304 + i * 0.001,
                longitude=121.4737 + i * 0.001,
                altitude=100.0 + i * 10,
                action_type="waypoint" if i > 1 else "takeoff" if i == 1 else "landing",
                flight_speed=10.0 + i,
                photo_interval=5
            )
            for i in range(1, 7)
        ]

        created_waypoints = await WaypointDB.batch_create_waypoints_for_mission(
            session, mission.id, waypoints_data
        )
        print(f"✓ 成功创建 {len(created_waypoints)} 个航点")
        for wp in created_waypoints:
            print(f"  - 序号 {wp.sequence}: {wp.action_type}, "
                  f"({wp.latitude:.4f}, {wp.longitude:.4f}), {wp.altitude}m")

        # 3. 查询任务的所有航点
        print("\n3. 查询任务的所有航点...")
        waypoints = await WaypointDB.get_waypoints_by_mission(session, mission.id)
        print(f"✓ 找到 {len(waypoints)} 个航点")

        # 4. 获取航点数量
        print("\n4. 获取航点数量...")
        count = await WaypointDB.get_waypoint_count_by_mission(session, mission.id)
        print(f"✓ 航点总数: {count}")

        # 5. 替换任务的所有航点（修改飞行路径）
        print("\n5. 替换任务的所有航点（新的飞行路径，8个航点）...")
        new_waypoints_data = [
            WaypointCreate(
                mission_id=mission.id,
                sequence=i,
                command=16,
                frame=3,
                latitude=31.2400 + i * 0.0015,  # 不同的坐标
                longitude=121.4800 + i * 0.0015,
                altitude=120.0 + i * 15,  # 不同的高度
                action_type="waypoint" if i > 1 else "takeoff" if i == 1 else "landing",
                flight_speed=12.0 + i,
                photo_interval=3
            )
            for i in range(1, 9)
        ]

        replaced_waypoints = await WaypointDB.replace_mission_waypoints(
            session, mission.id, new_waypoints_data
        )
        print(f"✓ 成功替换为 {len(replaced_waypoints)} 个新航点")
        for wp in replaced_waypoints[:3]:  # 只显示前3个
            print(f"  - 序号 {wp.sequence}: {wp.action_type}, "
                  f"({wp.latitude:.4f}, {wp.longitude:.4f}), {wp.altitude}m")
        print(f"  ... 还有 {len(replaced_waypoints) - 3} 个航点")

        # 6. 验证航点已被替换
        print("\n6. 验证航点已被替换...")
        new_count = await WaypointDB.get_waypoint_count_by_mission(session, mission.id)
        print(f"✓ 新的航点总数: {new_count}")

        # 7. 批量删除任务的所有航点
        print("\n7. 删除任务的所有航点...")
        deleted_count = await WaypointDB.delete_waypoints_by_mission(session, mission.id)
        print(f"✓ 删除了 {deleted_count} 个航点")

        # 8. 验证删除
        print("\n8. 验证航点已被删除...")
        final_count = await WaypointDB.get_waypoint_count_by_mission(session, mission.id)
        print(f"✓ 剩余航点数: {final_count}")

        return mission.id


async def test_multiple_missions_with_waypoints():
    """测试多个任务分别管理各自的航点"""
    print("\n" + "=" * 70)
    print("【测试多个任务的航点管理】")
    print("=" * 70)

    async with AsyncSessionLocal() as session:
        device_id = uuid4()
        missions = []

        # 1. 创建3个任务
        print("\n1. 创建3个任务...")
        for i in range(1, 4):
            mission = await MissionDB.create_mission(session, MissionCreate(
                name=f"任务 {i}",
                device_id=device_id,
                status="draft",
                execution_conditions={"task_id": i}
            ))
            missions.append(mission)
            print(f"✓ 创建任务: {mission.name} ({mission.id})")

        # 2. 为每个任务创建不同数量的航点
        print("\n2. 为每个任务创建航点...")
        waypoint_counts = [5, 8, 10]  # 每个任务的航点数

        for idx, mission in enumerate(missions):
            count = waypoint_counts[idx]
            waypoints_data = [
                WaypointCreate(
                    mission_id=mission.id,
                    sequence=i,
                    command=16,
                    frame=3,
                    latitude=31.2304 + idx * 0.01 + i * 0.001,
                    longitude=121.4737 + idx * 0.01 + i * 0.001,
                    altitude=100.0 + i * 10,
                    action_type="waypoint",
                    flight_speed=10.0 + i,
                    photo_interval=5
                )
                for i in range(1, count + 1)
            ]

            created = await WaypointDB.batch_create_waypoints_for_mission(
                session, mission.id, waypoints_data
            )
            print(f"  任务 {idx + 1}: 创建了 {len(created)} 个航点")

        # 3. 查询每个任务的航点
        print("\n3. 查询每个任务的航点...")
        for idx, mission in enumerate(missions):
            waypoints = await WaypointDB.get_waypoints_by_mission(session, mission.id)
            print(f"\n  任务 {idx + 1} ({mission.name}):")
            print(f"    航点数量: {len(waypoints)}")
            print(f"    航点范围: 序号 {waypoints[0].sequence} - {waypoints[-1].sequence}")
            print(f"    首个航点: ({waypoints[0].latitude:.4f}, {waypoints[0].longitude:.4f})")
            print(f"    末个航点: ({waypoints[-1].latitude:.4f}, {waypoints[-1].longitude:.4f})")

        # 4. 批量删除第2个任务的所有航点
        print("\n4. 删除第2个任务的所有航点...")
        deleted = await WaypointDB.delete_waypoints_by_mission(session, missions[1].id)
        print(f"✓ 删除了任务2的 {deleted} 个航点")

        # 5. 验证其他任务的航点未受影响
        print("\n5. 验证其他任务的航点未受影响...")
        for idx, mission in enumerate(missions):
            count = await WaypointDB.get_waypoint_count_by_mission(session, mission.id)
            print(f"  任务 {idx + 1}: {count} 个航点")

        print("\n✓ 多任务航点管理测试完成")

        # 清理：删除所有任务（会级联删除航点）
        print("\n清理测试数据...")
        for mission in missions:
            await MissionDB.delete_mission(session, mission.id)
        print("✓ 清理完成")


async def main():
    """主测试函数"""
    try:
        # 测试单个任务的批量航点操作
        mission_id = await test_batch_waypoints_for_mission()

        # 测试多个任务的航点管理
        await test_multiple_missions_with_waypoints()

        print("\n" + "=" * 70)
        print("✓ 所有批量操作测试完成!")
        print("=" * 70)

    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()

    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
