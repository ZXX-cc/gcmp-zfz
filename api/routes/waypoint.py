"""
航点管理路由
api/routes/waypoint.py
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import List

from api.models.requests import WaypointCreate, WaypointUpdate, WaypointBatch
from api.models.responses import WaypointResponse, APIResponse
from api.dependencies import get_waypoint_manager, require_connection
from modules.waypoint_manager import WaypointManager

router = APIRouter(prefix="/api/waypoints", tags=["Waypoints"])


@router.get("", response_model=List[WaypointResponse])
async def get_waypoints(
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """获取所有航点"""
    waypoints = waypoint_mgr.get_waypoints()
    return waypoints


@router.post("", response_model=APIResponse)
async def add_waypoint(
        waypoint: WaypointCreate,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """添加航点(支持完整参数)"""
    index = waypoint_mgr.add_waypoint(
        waypoint.lat,
        waypoint.lon,
        waypoint.alt or 100,
        waypoint.command,
        waypoint.frame,
        waypoint.param1 or 0.0,
        waypoint.param2 or 0.0,
        waypoint.param3 or 0.0,
        waypoint.param4 or 0.0,
        waypoint.autocontinue or 1
    )

    return APIResponse(
        success=True,
        message=f"航点已添加",
        data={"index": index}
    )


@router.put("/{index}", response_model=APIResponse)
async def update_waypoint(
        index: int,
        waypoint: WaypointUpdate,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """更新航点(支持完整参数)"""
    # 🔥 先获取现有航点
    existing_wp = None
    if 0 <= index < waypoint_mgr.get_waypoint_count():
        existing_wp = waypoint_mgr.wploader.wp(index)

    if not existing_wp:
        raise HTTPException(status_code=404, detail="航点不存在")

    # 🔥 使用新值或保留原值
    updated_wp = waypoint_mgr.wploader.wp(index)

    # 更新基本坐标
    if waypoint.lat is not None:
        updated_wp.x = waypoint.lat
    if waypoint.lon is not None:
        updated_wp.y = waypoint.lon
    if waypoint.alt is not None:
        updated_wp.z = waypoint.alt

    # 🔥 更新命令和参数
    if waypoint.command is not None:
        updated_wp.command = waypoint.command
    if waypoint.frame is not None:
        updated_wp.frame = waypoint.frame
    if waypoint.param1 is not None:
        updated_wp.param1 = waypoint.param1
    if waypoint.param2 is not None:
        updated_wp.param2 = waypoint.param2
    if waypoint.param3 is not None:
        updated_wp.param3 = waypoint.param3
    if waypoint.param4 is not None:
        updated_wp.param4 = waypoint.param4
    if waypoint.autocontinue is not None:
        updated_wp.autocontinue = waypoint.autocontinue

    # 应用更新
    waypoint_mgr.wploader.set(updated_wp, index)
    waypoint_mgr.log(f"更新航点 {index} (完整参数)")

    return APIResponse(success=True, message=f"航点 {index} 已更新")


@router.delete("/{index}", response_model=APIResponse)
async def delete_waypoint(
        index: int,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """删除航点"""
    success = waypoint_mgr.remove_waypoint(index)

    if success:
        return APIResponse(success=True, message=f"航点 {index} 已删除")
    else:
        raise HTTPException(status_code=404, detail="航点不存在")


@router.post("/clear", response_model=APIResponse)
async def clear_waypoints(
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """清除所有航点"""
    waypoint_mgr.clear_waypoints()
    return APIResponse(success=True, message="所有航点已清除")


@router.post("/load", response_model=APIResponse)
async def load_waypoints(
        batch: WaypointBatch,
        waypoint_mgr: WaypointManager = Depends(get_waypoint_manager)
):
    """批量加载航点(支持完整参数)"""
    waypoint_mgr.clear_waypoints()

    for wp in batch.waypoints:
        # 🔥 使用完整参数
        waypoint_mgr.add_waypoint(
            wp.lat,
            wp.lon,
            wp.alt or 100,
            wp.command,
            wp.frame,
            wp.param1 or 0.0,
            wp.param2 or 0.0,
            wp.param3 or 0.0,
            wp.param4 or 0.0,
            wp.autocontinue or 1
        )

    return APIResponse(
        success=True,
        message=f"已加载 {len(batch.waypoints)} 个航点",
        data={"count": len(batch.waypoints)}
    )
