from typing import Annotated

from fastapi import Depends, HTTPException, status
from pydantic_ai.models import Model

from app.config import get_settings
from app.llm.adapter import ModelNotConfiguredError, build_model


def get_model() -> Model:
    """FastAPI dependency: the real model. Tests replace it with the fake one."""
    try:
        return build_model(get_settings())
    except ModelNotConfiguredError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)) from None


AgentModel = Annotated[Model, Depends(get_model)]
