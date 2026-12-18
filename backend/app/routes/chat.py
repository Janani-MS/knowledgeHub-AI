import logging
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, field_validator

from ..auth import get_current_user_id
from ..services.rag_service import answer_question

logger = logging.getLogger(__name__)


class ChatRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        original_handler = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                return await original_handler(request)
            except RequestValidationError as error:
                raise HTTPException(status_code=400, detail="Invalid request.") from error

        return handler


router = APIRouter(route_class=ChatRoute)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    match_count: int = Field(default=5, ge=1, le=10, strict=True)
    document_id: UUID | None = None

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be blank.")
        return value


@router.post("/ask")
def ask(
    request: AskRequest, user_id: str = Depends(get_current_user_id)
) -> dict[str, Any]:
    try:
        return answer_question(
            request.question,
            user_id=user_id,
            match_count=request.match_count,
            document_id=str(request.document_id) if request.document_id else None,
        )
    except Exception as error:
        logger.error("Failed to answer question (%s).", type(error).__name__)
        raise HTTPException(
            status_code=500, detail="Failed to answer question."
        ) from error
