from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models.m4_schemas import (
    ApplicationStage,
    TrackedApplicationCreate,
    TrackedApplicationListResponse,
    TrackedApplicationMaterialsRequest,
    TrackedApplicationResponse,
    TrackedApplicationStatusUpdate,
    TrackedApplicationUpdate,
    TrackerDashboardResponse,
    TrackerRemindersResponse,
)
from app.services.application_tracker_service import ApplicationTrackerService

router = APIRouter(prefix="/tracker", tags=["Milestone 4 — Application Tracker"])


def get_tracker_service() -> ApplicationTrackerService:
    return ApplicationTrackerService.get_instance()


@router.post(
    "/applications",
    response_model=TrackedApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_tracked_application(
    req: TrackedApplicationCreate,
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    return service.create_application(req)


@router.get("/applications", response_model=TrackedApplicationListResponse)
async def list_tracked_applications(
    search: Optional[str] = Query(
        default=None,
        description="Case-insensitive substring match across company_name, role_title, and notes",
    ),
    status_filter: Optional[ApplicationStage] = Query(
        default=None,
        alias="status",
        description="Exact application lifecycle stage filter",
    ),
    lifecycle: Literal["all", "active", "completed"] = Query(
        default="all",
        description="Filter by active vs completed stages (Offer received, Rejected, Withdrawn)",
    ),
    deadline_before: Optional[str] = Query(default=None),
    deadline_after: Optional[str] = Query(default=None),
    applied_after: Optional[str] = Query(default=None),
    applied_before: Optional[str] = Query(default=None),
    sort_by: Literal["updated_at", "deadline_date", "applied_date", "company_name"] = Query(
        default="updated_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    return service.list_applications(
        search=search,
        status=status_filter,
        lifecycle=lifecycle,
        deadline_before=deadline_before,
        deadline_after=deadline_after,
        applied_after=applied_after,
        applied_before=applied_before,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/applications/{app_id}", response_model=TrackedApplicationResponse)
async def get_tracked_application(
    app_id: str,
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    app_item = service.get_application(app_id)
    if not app_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracked application '{app_id}' not found.",
        )
    return app_item


@router.patch("/applications/{app_id}", response_model=TrackedApplicationResponse)
async def update_tracked_application(
    app_id: str,
    req: TrackedApplicationUpdate,
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    updated = service.update_application(app_id, req)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracked application '{app_id}' not found.",
        )
    return updated


@router.patch("/applications/{app_id}/status", response_model=TrackedApplicationResponse)
async def transition_tracked_application_status(
    app_id: str,
    req: TrackedApplicationStatusUpdate,
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    updated = service.transition_status(app_id, req)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracked application '{app_id}' not found.",
        )
    return updated


@router.post("/applications/{app_id}/materials", response_model=TrackedApplicationResponse)
async def attach_application_materials(
    app_id: str,
    req: TrackedApplicationMaterialsRequest,
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    updated = service.attach_materials(app_id, req)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracked application '{app_id}' not found.",
        )
    return updated


@router.delete("/applications/{app_id}")
async def delete_tracked_application(
    app_id: str,
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    deleted = service.delete_application(app_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracked application '{app_id}' not found.",
        )
    return {"status": "deleted", "id": app_id}


@router.get("/dashboard", response_model=TrackerDashboardResponse)
async def get_tracker_dashboard(
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    return service.get_dashboard()


@router.get("/reminders", response_model=TrackerRemindersResponse)
async def get_tracker_reminders(
    window_days: int = Query(default=7, ge=1, le=90),
    service: ApplicationTrackerService = Depends(get_tracker_service),
):
    return service.get_reminders(window_days=window_days)
