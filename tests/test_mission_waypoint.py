"""
任务和航点管理测试
使用 pytest 框架
"""
import pytest
import asyncio
from uuid import uuid4
from database.mission_db import MissionDB
from database.waypoint_db import WaypointDB
from database.models.mission import MissionCreate
from database.models.waypoint import WaypointCreate


# 使用 pytest-asyncio 的 fixture
@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def test_device_id():
    """测试设备ID"""
    return uuid4()


@pytest.fixture
async def test_mission(test_device_id):
    """创建测试任务"""
    mission_data = MissionCreate(
        name="测试飞行任务",
        device_id=test_device_id,
        status="draft",
        execution_conditions={"weather": "sunny", "wind_speed": 5}
    )
    mission = await MissionDB.create_mission(mission_data)
    yield mission
    # 清理
    try:
        await MissionDB.delete_mission(mission.id)
    except:
        pass


class TestMissionCRUD:
    """任务CRUD测试类"""

    @pytest.mark.asyncio
    async def test_create_mission(self, test_device_id):
        """测试创建任务"""
        mission_data = MissionCreate(
            name="创建测试任务",
            device_id=test_device_id,
            status="draft",
            execution_conditions={"test": "data"}
        )

        mission = await MissionDB.create_mission(mission_data)

        assert mission.id is not None
        assert mission.name == "创建测试任务"
        assert mission.status == "draft"
        assert mission.device_id == test_device_id

        # 清理
        await MissionDB.delete_mission(mission.id)

    @pytest.mark.asyncio
    async def test_get_mission_by_id(self, test_mission):
        """测试根据ID查询任务"""
        mission = await MissionDB.get_mission_by_id(test_mission.id)

        assert mission is not None
        assert mission.id == test_mission.id
        assert mission.name == test_mission.name

    @pytest.mark.asyncio
    async def test_get_all_missions(self, test_device_id):
        """测试查询所有任务"""
        # 创建多个任务
        missions_to_create = []
        for i in range(3):
            mission_data = MissionCreate(
                name=f"测试任务 {i}",
                device_id=test_device_id,
                status="draft" if i % 2 == 0 else "uploaded"
            )
            mission = await MissionDB.create_mission(mission_data)
            missions_to_create.append(mission)

        # 查询所有任务
        all_missions = await MissionDB.get_all_missions(device_id=test_device_id)

        assert len(all_missions) >= 3

        # 清理
        for mission in missions_to_create:
            await MissionDB.delete_mission(mission.id)

    @pytest.mark.asyncio
    async def test_update_mission(self, test_mission):
        """测试更新任务"""
        updated = await MissionDB.update_mission(
            test_mission.id,
            name="更新后的名称",
            status="uploaded"
        )

        assert updated is not None
        assert updated.name == "更新后的名称"
        assert updated.status == "uploaded"

    @pytest.mark.asyncio
    async def test_delete_mission(self, test_device_id):
        """测试删除任务"""
        # 创建一个临时任务
        mission_data = MissionCreate(
            name="待删除任务",
            device_id=test_device_id,
            status="draft"
        )
        mission = await MissionDB.create_mission(mission_data)

        # 删除任务
        deleted = await MissionDB.delete_mission(mission.id)
        assert deleted is True

        # 验证已删除
        fetched = await MissionDB.get_mission_by_id(mission.id)
        assert fetched is None

    @pytest.mark.asyncio
    async def test_get_mission_count(self, test_device_id):
        """测试获取任务总数"""
        # 创建任务
        missions = []
        for i in range(2):
            mission_data = MissionCreate(
                name=f"计数测试任务 {i}",
                device_id=test_device_id,
                status="draft"
            )
            mission = await MissionDB.create_mission(mission_data)
            missions.append(mission)

        # 获取总数
        count = await MissionDB.get_mission_count(device_id=test_device_id)
        assert count >= 2

        # 清理
        for mission in missions:
            await MissionDB.delete_mission(mission.id)


class TestWaypointCRUD:
    """航点CRUD测试类"""

    @pytest.mark.asyncio
    async def test_create_waypoint(self, test_mission):
        """测试创建航点"""
        waypoint_data = WaypointCreate(
            mission_id=test_mission.id,
            sequence=1,
            command=16,
            frame=3,
            latitude=31.2304,
            longitude=121.4737,
            altitude=100.0,
            action_type="waypoint",
            flight_speed=10.0,
            photo_interval=5
        )

        waypoint = await WaypointDB.create_waypoint(waypoint_data)

        assert waypoint.id is not None
        assert waypoint.mission_id == test_mission.id
        assert waypoint.sequence == 1
        assert waypoint.latitude == 31.2304
        assert waypoint.action_type == "waypoint"

        # 清理
        await WaypointDB.delete_waypoint(waypoint.id)

    @pytest.mark.asyncio
    async def test_get_waypoint_by_id(self, test_mission):
        """测试根据ID查询航点"""
        # 创建航点
        waypoint_data = WaypointCreate(
            mission_id=test_mission.id,
            sequence=1,
            command=16,
            frame=3,
            latitude=31.2304,
            longitude=121.4737,
            altitude=100.0,
            action_type="waypoint"
        )
        created = await WaypointDB.create_waypoint(waypoint_data)

        # 查询
        waypoint = await WaypointDB.get_waypoint_by_id(created.id)

        assert waypoint is not None
        assert waypoint.id == created.id

        # 清理
        await WaypointDB.delete_waypoint(created.id)

    @pytest.mark.asyncio
    async def test_get_waypoints_by_mission(self, test_mission):
        """测试查询任务的所有航点"""
        # 批量创建航点
        waypoints_data = [
            WaypointCreate(
                mission_id=test_mission.id,
                sequence=i,
                command=16,
                frame=3,
                latitude=31.2304 + i * 0.001,
                longitude=121.4737 + i * 0.001,
                altitude=100.0,
                action_type="waypoint"
            )
            for i in range(1, 4)
        ]

        created = await WaypointDB.batch_create_waypoints(waypoints_data)

        # 查询
        waypoints = await WaypointDB.get_waypoints_by_mission(test_mission.id)

        assert len(waypoints) == 3
        assert waypoints[0].sequence == 1
        assert waypoints[1].sequence == 2
        assert waypoints[2].sequence == 3

        # 清理
        await WaypointDB.delete_waypoints_by_mission(test_mission.id)

    @pytest.mark.asyncio
    async def test_update_waypoint(self, test_mission):
        """测试更新航点"""
        # 创建航点
        waypoint_data = WaypointCreate(
            mission_id=test_mission.id,
            sequence=1,
            command=16,
            frame=3,
            latitude=31.2304,
            longitude=121.4737,
            altitude=100.0,
            action_type="waypoint",
            flight_speed=10.0
        )
        created = await WaypointDB.create_waypoint(waypoint_data)

        # 更新
        updated = await WaypointDB.update_waypoint(
            created.id,
            altitude=150.0,
            flight_speed=15.0,
            action_type="roi"
        )

        assert updated.altitude == 150.0
        assert updated.flight_speed == 15.0
        assert updated.action_type == "roi"

        # 清理
        await WaypointDB.delete_waypoint(created.id)

    @pytest.mark.asyncio
    async def test_delete_waypoint(self, test_mission):
        """测试删除航点"""
        # 创建航点
        waypoint_data = WaypointCreate(
            mission_id=test_mission.id,
            sequence=1,
            command=16,
            frame=3,
            latitude=31.2304,
            longitude=121.4737,
            altitude=100.0,
            action_type="waypoint"
        )
        created = await WaypointDB.create_waypoint(waypoint_data)

        # 删除
        deleted = await WaypointDB.delete_waypoint(created.id)
        assert deleted is True

        # 验证
        fetched = await WaypointDB.get_waypoint_by_id(created.id)
        assert fetched is None

    @pytest.mark.asyncio
    async def test_batch_create_waypoints(self, test_mission):
        """测试批量创建航点"""
        waypoints_data = [
            WaypointCreate(
                mission_id=test_mission.id,
                sequence=i,
                command=16,
                frame=3,
                latitude=31.2304 + i * 0.001,
                longitude=121.4737 + i * 0.001,
                altitude=100.0 + i * 10,
                action_type="waypoint"
            )
            for i in range(1, 6)
        ]

        created = await WaypointDB.batch_create_waypoints(waypoints_data)

        assert len(created) == 5
        assert all(wp.mission_id == test_mission.id for wp in created)

        # 清理
        await WaypointDB.delete_waypoints_by_mission(test_mission.id)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
