"""
航点数据库操作
database/waypoint_db.py
"""
from typing import List, Optional
from uuid import UUID
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from database.models import Waypoint
from database.schemas import WaypointCreate, WaypointUpdate


class WaypointDB:
    """航点数据库操作类"""

    @staticmethod
    async def create_waypoint(session: AsyncSession, waypoint: WaypointCreate) -> Waypoint:
        """创建单个航点"""
        db_waypoint = Waypoint(**waypoint.model_dump())
        session.add(db_waypoint)
        await session.commit()
        await session.refresh(db_waypoint)
        return db_waypoint

    @staticmethod
    async def get_waypoint_by_id(session: AsyncSession, waypoint_id: UUID) -> Optional[Waypoint]:
        """根据ID获取航点"""
        query = select(Waypoint).where(Waypoint.id == waypoint_id)
        result = await session.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_waypoints_by_mission(session: AsyncSession, mission_id: UUID) -> List[Waypoint]:
        """根据任务ID获取所有航点（按sequence排序）"""
        query = select(Waypoint).where(
            Waypoint.mission_id == mission_id
        ).order_by(Waypoint.sequence.asc())

        result = await session.execute(query)
        return result.scalars().all()

    @staticmethod
    async def update_waypoint(
        session: AsyncSession,
        waypoint_id: UUID,
        waypoint_update: WaypointUpdate
    ) -> Optional[Waypoint]:
        """更新单个航点"""
        query = select(Waypoint).where(Waypoint.id == waypoint_id)
        result = await session.execute(query)
        waypoint = result.scalars().first()

        if not waypoint:
            return None

        update_data = waypoint_update.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(waypoint, key, value)

        await session.commit()
        await session.refresh(waypoint)
        return waypoint

    @staticmethod
    async def delete_waypoint(session: AsyncSession, waypoint_id: UUID) -> bool:
        """删除单个航点"""
        query = select(Waypoint).where(Waypoint.id == waypoint_id)
        result = await session.execute(query)
        waypoint = result.scalars().first()

        if not waypoint:
            return False

        await session.delete(waypoint)
        await session.commit()
        return True

    @staticmethod
    async def batch_create_waypoints_for_mission(
        session: AsyncSession,
        mission_id: UUID,
        waypoints: List[WaypointCreate]
    ) -> List[Waypoint]:
        """
        批量为任务创建航点

        Args:
            session: 数据库会话
            mission_id: 任务ID
            waypoints: 航点列表

        Returns:
            创建的航点列表
        """
        # 验证所有航点都属于同一个任务
        for waypoint in waypoints:
            if waypoint.mission_id != mission_id:
                raise ValueError(f"航点 {waypoint.sequence} 的任务ID与目标任务ID不匹配")

        # 批量创建
        db_waypoints = [Waypoint(**waypoint.model_dump()) for waypoint in waypoints]
        session.add_all(db_waypoints)
        await session.commit()

        # 刷新所有对象以获取数据库生成的ID
        for waypoint in db_waypoints:
            await session.refresh(waypoint)

        return db_waypoints

    @staticmethod
    async def replace_mission_waypoints(
        session: AsyncSession,
        mission_id: UUID,
        waypoints: List[WaypointCreate]
    ) -> List[Waypoint]:
        """
        替换任务的所有航点（先删除旧的，再插入新的）

        Args:
            session: 数据库会话
            mission_id: 任务ID
            waypoints: 新的航点列表

        Returns:
            创建的航点列表
        """
        # 1. 删除该任务的所有现有航点
        await WaypointDB.delete_waypoints_by_mission(session, mission_id)

        # 2. 创建新航点
        return await WaypointDB.batch_create_waypoints_for_mission(
            session, mission_id, waypoints
        )

    @staticmethod
    async def delete_waypoints_by_mission(session: AsyncSession, mission_id: UUID) -> int:
        """
        删除任务的所有航点

        Args:
            session: 数据库会话
            mission_id: 任务ID

        Returns:
            删除的航点数量
        """
        query = delete(Waypoint).where(Waypoint.mission_id == mission_id)
        result = await session.execute(query)
        await session.commit()
        return result.rowcount

    @staticmethod
    async def batch_create_waypoints(
        session: AsyncSession,
        waypoints: List[WaypointCreate]
    ) -> List[Waypoint]:
        """
        批量创建航点（可以是不同任务的）

        Args:
            session: 数据库会话
            waypoints: 航点列表

        Returns:
            创建的航点列表
        """
        db_waypoints = [Waypoint(**waypoint.model_dump()) for waypoint in waypoints]
        session.add_all(db_waypoints)
        await session.commit()

        for waypoint in db_waypoints:
            await session.refresh(waypoint)

        return db_waypoints

    @staticmethod
    async def get_waypoint_count_by_mission(
        session: AsyncSession,
        mission_id: UUID
    ) -> int:
        """
        获取任务的航点数量

        Args:
            session: 数据库会话
            mission_id: 任务ID

        Returns:
            航点数量
        """
        query = select(Waypoint).where(Waypoint.mission_id == mission_id)
        result = await session.execute(query)
        return len(result.scalars().all())
