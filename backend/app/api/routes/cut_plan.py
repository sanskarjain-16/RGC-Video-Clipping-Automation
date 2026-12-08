from fastapi import APIRouter

from app.schemas.cut_plan import CutPlanResponse
from app.services.cut_plan_service import delete_cut_plan, generate_cut_plan, get_cut_plan

router = APIRouter(prefix="/files/{file_id}/cut-plan", tags=["cut-plan"])


@router.post("/generate", response_model=CutPlanResponse)
def create_cut_plan(file_id: str):
    return generate_cut_plan(file_id)


@router.get("", response_model=CutPlanResponse)
def read_cut_plan(file_id: str):
    return get_cut_plan(file_id)


@router.delete("")
def remove_cut_plan(file_id: str):
    return delete_cut_plan(file_id)
