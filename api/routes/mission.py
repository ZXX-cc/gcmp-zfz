"""
任务管理路由（最终版 - 使用后台任务）
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from uuid import UUID
import asyncio
from typing import Dict, Optional ,List

from api.models.requests import SetCurrentWaypoint, SaveRequest
from api.models.responses import APIResponse, MissionStatus
from api.dependencies import get_waypoint_manager
from modules.waypoint_manager import WaypointManager
from database.connection import AsyncSessionLocal
from database.mission_db import MissionDB
from database.waypoint_db import WaypointDB

router = APIRouter(prefix="/api/mission", tags=["Mission"])


class MissionWithWaypoints(BaseModel):
    """任务及其航点的响应模型"""
    id: UUID
    name: str
    device_id: UUID
    status: str
    execution_conditions: Optional[Dict] = None
    created_time: str
    updated_time: Optional[str] = None
    waypoint_count: int
    waypoints: List[Dict]  # 航点列表


class MissionQueryParams(BaseModel):
    """任务查询参数"""
    device_id: Optional[str] = None
    status: Optional[str] = None
    limit: int = 100
    offset: int = 0
    include_waypoints: bool = True  # 是否包含航点详情

class MissionInfoRequest(BaseModel):
    """任务信息请求模型"""
    mission_name: str
    device_id: str
    execution_conditions: Optional[Dict] = None


@router.post("/set-info", response_model=APIResponse)
async def set_mission_info(
        request: MissionInfoRequest,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """设置任务信息（在上传前调用）"""
    try:
        if not waypoint_mgr:
            raise HTTPException(status_code=500, detail="WaypointManager未初始化")

        try:
            UUID(request.device_id)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"device_id 必须是有效的UUID格式: {request.device_id}"
            )

        waypoint_mgr.set_mission_info(
            mission_name=request.mission_name,
            device_id=request.device_id,
            execution_conditions=request.execution_conditions
        )

        return APIResponse(
            success=True,
            message="任务信息已设置，上传后将自动保存到数据库",
            data={
                "mission_name": request.mission_name,
                "device_id": request.device_id,
                "execution_conditions": request.execution_conditions
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"设置任务信息失败: {str(e)}")


@router.post("/upload", response_model=APIResponse)
async def upload_mission(
        background_tasks: BackgroundTasks,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """
    上传任务到飞行器并自动保存到数据库

    使用 FastAPI BackgroundTasks 在后台异步保存数据库
    """
    if waypoint_mgr.get_waypoint_count() == 0:
        raise HTTPException(status_code=400, detail="没有航点可上传")

    # 同步上传任务
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(waypoint_mgr.upload_mission, 10.0)
        success = future.result()

    if success:
        # 🔥 如果设置了任务信息，添加后台任务保存数据库
        if waypoint_mgr.current_mission_info:
            background_tasks.add_task(
                waypoint_mgr._save_mission_to_database_async
            )

            return APIResponse(
                success=True,
                message="任务上传成功，正在后台保存到数据库",
                data={"count": waypoint_mgr.get_waypoint_count()}
            )
        else:
            return APIResponse(
                success=True,
                message="任务上传成功（未设置任务信息，未保存到数据库）",
                data={"count": waypoint_mgr.get_waypoint_count()}
            )
    else:
        return APIResponse(
            success=False,
            message="任务上传超时或失败"
        )


@router.post("/request", response_model=APIResponse)
async def request_mission(
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """从飞行器请求任务"""
    if waypoint_mgr.is_requesting:
        return APIResponse(
            success=False,
            message="正在请求中，请稍候",
            data={"count": waypoint_mgr.get_waypoint_count()}
        )

    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(waypoint_mgr.request_mission_list, 8.0)
        completed = future.result()

    if completed:
        return APIResponse(
            success=True,
            message="任务列表已接收",
            data={"count": waypoint_mgr.get_waypoint_count()}
        )
    else:
        return APIResponse(
            success=False,
            message=f"接收超时，已收到 {waypoint_mgr.get_waypoint_count()}/{waypoint_mgr.mission_count} 个航点",
            data={
                "count": waypoint_mgr.get_waypoint_count(),
                "expected": waypoint_mgr.mission_count
            }
        )


@router.post("/current", response_model=APIResponse)
async def set_current_waypoint(
        request: SetCurrentWaypoint,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """设置当前航点"""
    if request.waypoint >= waypoint_mgr.get_waypoint_count():
        raise HTTPException(status_code=400, detail="航点序号超出范围")

    success = waypoint_mgr.set_current_waypoint(request.waypoint, request.reset)

    if success:
        return APIResponse(
            success=True,
            message=f"当前航点已设置为 {request.waypoint}",
            data={"waypoint": request.waypoint}
        )
    else:
        raise HTTPException(status_code=500, detail="发送命令失败")


@router.get("/home", response_model=APIResponse)
async def get_home(
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """获取Home位置"""
    waypoint_mgr.request_home_position()

    await asyncio.sleep(0.5)

    if waypoint_mgr.home_position:
        return APIResponse(
            success=True,
            message="Home位置已获取",
            data={"home": waypoint_mgr.home_position}
        )
    else:
        return APIResponse(
            success=False,
            message="Home位置请求已发送，等待响应"
        )


@router.get("/status", response_model=MissionStatus)
async def get_mission_status(
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """获取任务状态"""
    return MissionStatus(
        total=waypoint_mgr.get_waypoint_count(),
        current=waypoint_mgr.current_waypoint,
        loaded=not waypoint_mgr.is_requesting,
        uploading=not waypoint_mgr.mission_upload_complete.is_set()
    )


@router.post("/save", response_model=APIResponse)
async def save_waypoints(
        request: SaveRequest,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """保存航点（返回JSON数据）"""
    waypoints = waypoint_mgr.get_waypoints()

    return APIResponse(
        success=True,
        message=f"航点数据已准备",
        data={
            "filename": request.filename,
            "format": request.format,
            "waypoints": waypoints
        }
    )


@router.get("/list", response_model=APIResponse)
async def get_missions(
        device_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        include_waypoints: bool = True
):
    """
    查询任务列表（包含航点信息）

    参数:
    - device_id: 设备ID (可选，UUID格式)
    - status: 任务状态 (可选，如 'draft', 'uploaded', 'completed')
    - limit: 返回数量限制 (默认100)
    - offset: 偏移量 (默认0)
    - include_waypoints: 是否包含航点详情 (默认True)
    """
    try:
        # 验证device_id格式
        device_uuid = None
        if device_id:
            try:
                device_uuid = UUID(device_id)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"device_id 必须是有效的UUID格式: {device_id}"
                )

        async with AsyncSessionLocal() as session:
            # 查询任务列表
            missions = await MissionDB.get_all_missions(
                session=session,
                device_id=device_uuid,
                status=status,
                limit=limit,
                offset=offset
            )

            # 构建响应数据
            result = []
            for mission in missions:
                # 查询该任务的航点
                waypoints = await WaypointDB.get_waypoints_by_mission(
                    session, mission.id
                )

                mission_data = {
                    "id": str(mission.id),
                    "name": mission.name,
                    "device_id": str(mission.device_id),
                    "status": mission.status,
                    "execution_conditions": mission.execution_conditions,
                    "created_time": mission.created_time.isoformat(),
                    "updated_time": mission.updated_time.isoformat() if mission.updated_time else None,
                    "waypoint_count": len(waypoints)
                }

                # 如果需要包含航点详情
                if include_waypoints:
                    mission_data["waypoints"] = [
                        {
                            "id": str(wp.id),
                            "sequence": wp.sequence,
                            "command": wp.command,
                            "frame": wp.frame,
                            "latitude": wp.latitude,
                            "longitude": wp.longitude,
                            "altitude": wp.altitude,
                            "action_type": wp.action_type,
                            "flight_speed": wp.flight_speed,
                            "photo_interval": wp.photo_interval
                        }
                        for wp in waypoints
                    ]

                result.append(mission_data)

            # 获取总数
            total_count = await MissionDB.get_mission_count(
                session=session,
                device_id=device_uuid,
                status=status
            )

            return APIResponse(
                success=True,
                message=f"查询成功，共找到 {len(result)} 个任务",
                data={
                    "missions": result,
                    "total": total_count,
                    "limit": limit,
                    "offset": offset
                }
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"查询任务失败: {str(e)}"
        )


@router.get("/detail/{mission_id}", response_model=APIResponse)
async def get_mission_detail(mission_id: str):
    """
    获取单个任务的详细信息（包含所有航点）

    参数:
    - mission_id: 任务ID (UUID格式)
    """
    try:
        # 验证UUID格式
        try:
            mission_uuid = UUID(mission_id)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"mission_id 必须是有效的UUID格式: {mission_id}"
            )

        async with AsyncSessionLocal() as session:
            # 查询任务
            mission = await MissionDB.get_mission_by_id(session, mission_uuid)

            if not mission:
                raise HTTPException(
                    status_code=404,
                    detail=f"任务不存在: {mission_id}"
                )

            # 查询航点
            waypoints = await WaypointDB.get_waypoints_by_mission(
                session, mission_uuid
            )

            return APIResponse(
                success=True,
                message="查询成功",
                data={
                    "id": str(mission.id),
                    "name": mission.name,
                    "device_id": str(mission.device_id),
                    "status": mission.status,
                    "execution_conditions": mission.execution_conditions,
                    "created_time": mission.created_time.isoformat(),
                    "updated_time": mission.updated_time.isoformat() if mission.updated_time else None,
                    "waypoint_count": len(waypoints),
                    "waypoints": [
                        {
                            "id": str(wp.id),
                            "sequence": wp.sequence,
                            "command": wp.command,
                            "frame": wp.frame,
                            "latitude": wp.latitude,
                            "longitude": wp.longitude,
                            "altitude": wp.altitude,
                            "action_type": wp.action_type,
                            "flight_speed": wp.flight_speed,
                            "photo_interval": wp.photo_interval
                        }
                        for wp in waypoints
                    ]
                }
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"查询任务详情失败: {str(e)}"
        )


@router.delete("/delete/{mission_id}", response_model=APIResponse)
async def delete_mission(mission_id: str):
    """
    删除任务及其所有航点

    参数:
    - mission_id: 任务ID (UUID格式)

    注意: 此操作会级联删除该任务的所有航点，不可恢复！
    """
    try:
        # 验证UUID格式
        try:
            mission_uuid = UUID(mission_id)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"mission_id 必须是有效的UUID格式: {mission_id}"
            )

        async with AsyncSessionLocal() as session:
            # 检查任务是否存在
            mission = await MissionDB.get_mission_by_id(session, mission_uuid)

            if not mission:
                raise HTTPException(
                    status_code=404,
                    detail=f"任务不存在: {mission_id}"
                )

            # 先查询航点数量（用于返回信息）
            waypoint_count = await WaypointDB.get_waypoint_count_by_mission(
                session, mission_uuid
            )

            mission_name = mission.name

            # 删除任务（会级联删除航点）
            success = await MissionDB.delete_mission(session, mission_uuid)

            if success:
                return APIResponse(
                    success=True,
                    message=f"任务 '{mission_name}' 已删除（包含 {waypoint_count} 个航点）",
                    data={
                        "deleted_mission_id": mission_id,
                        "deleted_waypoint_count": waypoint_count
                    }
                )
            else:
                raise HTTPException(
                    status_code=500,
                    detail="删除任务失败"
                )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除任务失败: {str(e)}"
        )


@router.delete("/batch-delete", response_model=APIResponse)
async def batch_delete_missions(mission_ids: List[str]):
    """
    批量删除任务

    请求体:
    {
        "mission_ids": ["uuid1", "uuid2", ...]
    }
    """
    if not mission_ids:
        raise HTTPException(
            status_code=400,
            detail="mission_ids 不能为空"
        )

    try:
        # 验证所有UUID格式
        mission_uuids = []
        for mid in mission_ids:
            try:
                mission_uuids.append(UUID(mid))
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"无效的UUID格式: {mid}"
                )

        async with AsyncSessionLocal() as session:
            deleted_count = 0
            total_waypoints = 0
            failed_missions = []

            for mission_uuid in mission_uuids:
                try:
                    # 查询航点数量
                    waypoint_count = await WaypointDB.get_waypoint_count_by_mission(
                        session, mission_uuid
                    )

                    # 删除任务
                    success = await MissionDB.delete_mission(session, mission_uuid)

                    if success:
                        deleted_count += 1
                        total_waypoints += waypoint_count
                    else:
                        failed_missions.append(str(mission_uuid))

                except Exception as e:
                    failed_missions.append(f"{mission_uuid} (错误: {str(e)})")

            return APIResponse(
                success=len(failed_missions) == 0,
                message=f"成功删除 {deleted_count}/{len(mission_ids)} 个任务（共 {total_waypoints} 个航点）",
                data={
                    "deleted_count": deleted_count,
                    "total_waypoints_deleted": total_waypoints,
                    "failed_missions": failed_missions if failed_missions else None
                }
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"批量删除任务失败: {str(e)}"
        )