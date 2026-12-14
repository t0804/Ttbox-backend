"""工具箱接口：查询/管理插件可见性。"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.auth import require_owner
from app.services import tools as repo

router = APIRouter(prefix="/tools", tags=["tools"])

TOOL_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class ToolVisibility(BaseModel):
    hidden: list[str] = Field(default_factory=list, max_length=500)


class ToolVisibilityUpdate(BaseModel):
    # 省略 hidden 时表示全部可见；显式传空数组同理
    hidden: list[str] = Field(default_factory=list, max_length=500)

    @field_validator("hidden")
    @classmethod
    def _clean_hidden(cls, value: list[str]) -> list[str]:
        result: list[str] = []
        for raw in value:
            tool_id = (raw or "").strip()
            if not tool_id:
                continue
            if not TOOL_ID_PATTERN.fullmatch(tool_id):
                raise ValueError(f"非法的工具 id：{tool_id}")
            if tool_id not in result:
                result.append(tool_id)
        return result


@router.get("/visibility", response_model=ToolVisibility)
def get_visibility() -> dict:
    """公开读取：前端据此过滤工具箱和插件详情页。"""
    return {"hidden": repo.get_hidden_tools()}


@router.put("/visibility", response_model=ToolVisibility)
def update_visibility(
    payload: ToolVisibilityUpdate, _owner: None = Depends(require_owner)
) -> dict:
    """管理员整体覆盖隐藏列表：`hidden` 之外的已注册插件都视为可见。"""
    hidden = repo.set_hidden_tools(payload.hidden)
    return {"hidden": hidden}
