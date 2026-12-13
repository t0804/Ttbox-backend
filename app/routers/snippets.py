"""代码库接口：片段的增删改查、搜索、统计与导出。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.auth import require_owner
from app.services import snippets as repo

router = APIRouter(prefix="/snippets", tags=["snippets"])


class SnippetPayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: str = Field(default="text", max_length=50)
    code: str = Field(default="", max_length=200_000)
    description: str = Field(default="", max_length=5_000)
    tags: list[str] = Field(default_factory=list)
    favorite: bool = False

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("标题不能为空")
        return value

    @field_validator("language")
    @classmethod
    def _normalize_language(cls, value: str) -> str:
        return value.strip() or "text"

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        return repo.clean_tags(value)


class Snippet(SnippetPayload):
    id: int
    created_at: str
    updated_at: str


class SnippetList(BaseModel):
    items: list[Snippet]
    total: int
    limit: int
    offset: int


@router.get("/meta")
def snippet_meta() -> dict:
    return repo.get_meta()


@router.get("/export")
def export_snippets(_owner: None = Depends(require_owner)) -> JSONResponse:
    payload = {
        "version": 1,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "items": repo.export_snippets(),
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="ttbox-snippets.json"'},
    )


@router.get("", response_model=SnippetList)
def list_snippets(
    q: str = "",
    language: str = "",
    tag: str = "",
    favorite: bool = False,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict:
    items, total = repo.list_snippets(
        q=q.strip(),
        language=language.strip(),
        tag=tag.strip(),
        favorite=True if favorite else None,
        limit=limit,
        offset=offset,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=Snippet, status_code=201)
def create_snippet(payload: SnippetPayload, _owner: None = Depends(require_owner)) -> dict:
    return repo.create_snippet(payload.model_dump())


@router.get("/{snippet_id}", response_model=Snippet)
def get_snippet(snippet_id: int) -> dict:
    snippet = repo.get_snippet(snippet_id)
    if not snippet:
        raise HTTPException(404, "片段不存在")
    return snippet


@router.put("/{snippet_id}", response_model=Snippet)
def update_snippet(
    snippet_id: int,
    payload: SnippetPayload,
    _owner: None = Depends(require_owner),
) -> dict:
    snippet = repo.update_snippet(snippet_id, payload.model_dump())
    if not snippet:
        raise HTTPException(404, "片段不存在")
    return snippet


@router.delete("/{snippet_id}", status_code=204)
def delete_snippet(snippet_id: int, _owner: None = Depends(require_owner)) -> Response:
    if not repo.delete_snippet(snippet_id):
        raise HTTPException(404, "片段不存在")
    return Response(status_code=204)
