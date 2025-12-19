"""
任务数据库操作
database/mission_db.py
"""
from typing import List, Optional
from uuid import UUID
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from database.models import Mission
from database.schemas import MissionCreate, MissionUpdate


class MissionDB:
    """任务数据库操作类"""

    @staticmethod
    async def create_mission(session: AsyncSession, mission: MissionCreate) -> Mission:
        """创建任务"""
        db_mission = Mission(**mission.model_dump())
        session.add(db_mission)
        await session.commit()
        await session.refresh(db_mission)
        return db_mission

    @staticmethod
    async def get_mission_by_id(session: AsyncSession, mission_id: UUID) -> Optional[Mission]:
        """根据ID获取任务"""
        query = select(Mission).where(Mission.id == mission_id)
        result = await session.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_all_missions(
        session: AsyncSession,
        device_id: Optional[UUID] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Mission]:
        """获取所有任务（支持筛选）"""
        query = select(Mission)

        conditions = []
        if device_id:
            conditions.append(Mission.device_id == device_id)
        if status:
            conditions.append(Mission.status == status)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.order_by(Mission.created_time.desc()).limit(limit).offset(offset)
        result = await session.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_missions_with_waypoints(
        session: AsyncSession,
        device_id: Optional[UUID] = None
    ) -> List[Mission]:
        """获取包含航点的任务"""
        query = select(Mission).options(selectinload(Mission.waypoints))

        if device_id:
            query = query.where(Mission.device_id == device_id)

        query = query.order_by(Mission.created_time.desc())
        result = await session.execute(query)
        return result.scalars().all()

    @staticmethod
    async def update_mission(
        session: AsyncSession,
        mission_id: UUID,
        mission_update: MissionUpdate
    ) -> Optional[Mission]:
        """更新任务"""
        query = select(Mission).where(Mission.id == mission_id)
        result = await session.execute(query)
        mission = result.scalars().first()

        if not mission:
            return None

        update_data = mission_update.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(mission, key, value)

        await session.commit()
        await session.refresh(mission)
        return mission

    @staticmethod
    async def delete_mission(session: AsyncSession, mission_id: UUID) -> bool:
        """删除任务（级联删除航点）"""
        query = select(Mission).where(Mission.id == mission_id)
        result = await session.execute(query)
        mission = result.scalars().first()

        if not mission:
            return False

        await session.delete(mission)
        await session.commit()
        return True

    @staticmethod
    async def get_mission_count(
        session: AsyncSession,
        device_id: Optional[UUID] = None,
        status: Optional[str] = None
    ) -> int:
        """获取任务总数"""
        query = select(Mission)

        conditions = []
        if device_id:
            conditions.append(Mission.device_id == device_id)
        if status:
            conditions.append(Mission.status == status)

        if conditions:
            query = query.where(and_(*conditions))

        result = await session.execute(query)
        return len(result.scalars().all())
