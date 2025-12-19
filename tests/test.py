"""
任务和航点管理测试
"""
import asyncio
from uuid import UUID, uuid4
from database.connection import init_db, close_db, AsyncSessionLocal
from database.mission_db import MissionDB
from database.waypoint_db import WaypointDB
from database.schemas import MissionCreate, MissionUpdate, WaypointCreate, WaypointUpdate


async def test_mission_crud():
    """测试任务CRUD操作"""
    print("=" * 60)
    print("【测试任务CRUD操作】")
    print("=" * 60)

    async with AsyncSessionLocal() as session:
        device_id = uuid4()

        # 1. 创建任务
        print("\n1. 创建任务...")
        mission_data = MissionCreate(
            name="测试飞行任务",
            device_id=device_id,
            status="draft",
            execution_conditions={"weather": "sunny", "wind_speed": 5}
        )
        mission = await MissionDB.create_mission(session, mission_data)
        print(f"✓ 任务创建成功: {mission.id}")
        print(f"  名称: {mission.name}")
        print(f"  设备ID: {mission.device_id}")
        print(f"  状态: {mission.status}")

        # 2. 查询单个任务
        print("\n2. 查询单个任务...")
        fetched_mission = await MissionDB.get_mission_by_id(session, mission.id)
        if fetched_mission:
            print(f"✓ 查询成功: {fetched_mission.name}")

        # 3. 创建更多任务
        print("\n3. 创建更多测试任务...")
        for i in range(3):
            await MissionDB.create_mission(session, MissionCreate(
                name=f"测试任务 {i+2}",
                device_id=device_id,
                status="draft" if i % 2 == 0 else "uploaded"
            ))
        print("✓ 创建了3个额外任务")

        # 4. 查询所有任务
        print("\n4. 查询所有任务...")
        all_missions = await MissionDB.get_all_missions(session)
        print(f"✓ 共找到 {len(all_missions)} 个任务")
        for m in all_missions:
            print(f"  - {m.name} ({m.status})")

        # 5. 按设备ID筛选
        print(f"\n5. 按设备ID筛选任务...")
        device_missions = await MissionDB.get_all_missions(session, device_id=device_id)
        print(f"✓ 设备 {device_id} 有 {len(device_missions)} 个任务")

        # 6. 按状态筛选
        print(f"\n6. 按状态筛选任务...")
        draft_missions = await MissionDB.get_all_missions(session, status="draft")
        print(f"✓ 状态为 'draft' 的任务: {len(draft_missions)} 个")

        # 7. 更新任务
        print("\n7. 更新任务...")
        updated_mission = await MissionDB.update_mission(
            session,
            mission.id,
            MissionUpdate(name="更新后的任务名称", status="uploaded")
        )
        if updated_mission:
            print(f"✓ 更新成功: {updated_mission.name}, 状态: {updated_mission.status}")

        # 8. 获取任务总数
        print("\n8. 获取任务总数...")
        count = await MissionDB.get_mission_count(session)
        print(f"✓ 总任务数: {count}")

        # 返回一个未删除的任务ID用于测试航点
        return device_id, all_missions[0].id if all_missions else None


async def test_waypoint_crud(mission_id: UUID):
    """测试航点CRUD操作"""
    print("\n" + "=" * 60)
    print("【测试航点CRUD操作】")
    print("=" * 60)

    async with AsyncSessionLocal() as session:
        # 1. 创建单个航点（包含flight_speed和photo_interval）
        print("\n1. 创建航点（带飞行速度和拍照间隔）...")
        waypoint_data = WaypointCreate(
            mission_id=mission_id,
            sequence=1,
            command=16,
            frame=3,
            latitude=31.2304,
            longitude=121.4737,
            altitude=100.0,
            action_type="waypoint",
            flight_speed=10.0,  # 飞行速度 10m/s
            photo_interval=5     # 拍照间隔 5秒
        )
        waypoint = await WaypointDB.create_waypoint(session, waypoint_data)
        print(f"✓ 航点创建成功: {waypoint.id}")
        print(f"  序号: {waypoint.sequence}")
        print(f"  位置: ({waypoint.latitude}, {waypoint.longitude})")
        print(f"  高度: {waypoint.altitude}m")
        print(f"  动作类型: {waypoint.action_type}")
        print(f"  飞行速度: {waypoint.flight_speed}m/s")
        print(f"  拍照间隔: {waypoint.photo_interval}秒")

        # 2. 批量创建航点
        print("\n2. 批量创建航点...")
        waypoints_data = [
            WaypointCreate(
                mission_id=mission_id,
                sequence=i,
                command=16,
                frame=3,
                latitude=31.2304 + i * 0.001,
                longitude=121.4737 + i * 0.001,
                altitude=100.0 + i * 10,
                action_type="waypoint",
                flight_speed=10.0 + i,
                photo_interval=5
            )
            for i in range(2, 6)
        ]
        created_waypoints = await WaypointDB.batch_create_waypoints(session, waypoints_data)
        print(f"✓ 批量创建了 {len(created_waypoints)} 个航点")

        # 3. 查询任务的所有航点
        print(f"\n3. 查询任务的所有航点...")
        mission_waypoints = await WaypointDB.get_waypoints_by_mission(session, mission_id)
        print(f"✓ 任务有 {len(mission_waypoints)} 个航点")
        for wp in mission_waypoints:
            print(f"  - 序号 {wp.sequence}: ({wp.latitude:.4f}, {wp.longitude:.4f}) "
                  f"@ {wp.altitude}m, 速度: {wp.flight_speed}m/s, 拍照间隔: {wp.photo_interval}s")

        # 4. 查询单个航点
        print("\n4. 查询单个航点...")
        fetched_waypoint = await WaypointDB.get_waypoint_by_id(session, waypoint.id)
        if fetched_waypoint:
            print(f"✓ 查询成功: 序号 {fetched_waypoint.sequence}")

        # 5. 更新航点
        print("\n5. 更新航点...")
        updated_waypoint = await WaypointDB.update_waypoint(
            session,
            waypoint.id,
            WaypointUpdate(
                altitude=150.0,
                flight_speed=15.0,
                photo_interval=3,
                action_type="roi"
            )
        )
        if updated_waypoint:
            print(f"✓ 更新成功: 高度 {updated_waypoint.altitude}m, "
                  f"速度 {updated_waypoint.flight_speed}m/s, "
                  f"拍照间隔 {updated_waypoint.photo_interval}s, "
                  f"类型 {updated_waypoint.action_type}")

        # 6. 删除单个航点
        print("\n6. 删除单个航点...")
        deleted = await WaypointDB.delete_waypoint(session, waypoint.id)
        if deleted:
            print(f"✓ 航点已删除")

        # 验证删除
        remaining = await WaypointDB.get_waypoints_by_mission(session, mission_id)
        print(f"✓ 剩余航点数: {len(remaining)}")

        # # 7. 删除所有航点
        # print("\n7. 删除任务的所有航点...")
        # deleted_count = await WaypointDB.delete_waypoints_by_mission(session, mission_id)
        # print(f"✓ 删除了 {deleted_count} 个航点")


async def main():
    """主测试函数"""
    try:
        # 注意：不要调用 init_db()，因为表已经存在
        # 如果需要重新创建表，可以取消下面的注释
        # print("初始化数据库...")
        # await init_db()
        # print("✓ 数据库初始化完成\n")

        # 测试任务CRUD
        device_id, mission_id = await test_mission_crud()

        # 如果有可用的任务ID，测试航点CRUD
        if mission_id:
            await test_waypoint_crud(mission_id)
        else:
            print("\n⚠ 没有可用的任务ID，跳过航点测试")

        print("\n" + "=" * 60)
        print("✓ 所有测试完成!")
        print("=" * 60)

    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 关闭数据库
        print("\n关闭数据库连接...")
        await close_db()
        print("✓ 数据库连接已关闭")


if __name__ == "__main__":
    asyncio.run(main())
