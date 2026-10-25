from fastapi import APIRouter

router = APIRouter(prefix="/interaction", tags=["interaction"])


@router.get("/status", status_code=200)
async def interaction() -> dict[str, str]:
    return {"status": "ok"}
