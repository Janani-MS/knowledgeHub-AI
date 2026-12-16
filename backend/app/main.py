from fastapi import FastAPI

from .routes.chat import router as chat_router
from .routes.documents import router as documents_router

app = FastAPI(title="KnowledgeHub AI")
app.include_router(chat_router)
app.include_router(documents_router)


@app.get("/")
def welcome() -> dict[str, str]:
    return {"message": "Welcome to KnowledgeHub AI!"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/about")
def about() -> dict[str, str]:
    return {
        "name": "KnowledgeHub AI",
        "purpose": "An AI-powered hub for organizing and retrieving knowledge.",
    }
