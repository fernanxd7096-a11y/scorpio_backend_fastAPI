from fastapi import APIRouter

from app.api.v1.routes import chat, conversations, datasets, drill, etl, feedback, learn, risk

api_router = APIRouter(prefix="/api/v1")

# ── Endpoints originales ──
api_router.include_router(etl.router, tags=["ETL"])
api_router.include_router(chat.router, tags=["Chat"])
api_router.include_router(risk.router, tags=["Riesgo"])
api_router.include_router(learn.router, tags=["Aprendizaje"])
api_router.include_router(drill.router, tags=["Simulacros"])

# ── Nuevos endpoints ──
api_router.include_router(conversations.router, tags=["Conversaciones"])
api_router.include_router(feedback.router, tags=["Feedback y Correcciones"])
api_router.include_router(datasets.router, tags=["Análisis de Datos"])