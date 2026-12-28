from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()
_SUBSCRIPTIONS: dict[str, dict] = {}


class PushSub(BaseModel):
    user_id: str
    subscription: dict


@router.post("/subscribe")
def subscribe(sub: PushSub):
    _SUBSCRIPTIONS[sub.user_id] = sub.subscription
    return {"status": "subscribed", "user_id": sub.user_id}