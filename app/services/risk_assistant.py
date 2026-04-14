"""SCORPIO - Asistente de IA con aprendizaje, diálogo y auto-reflexión.

Capacidades:
1. Respuestas basadas en patrones de riesgo indexados
2. Memoria de interacciones previas (aprendizaje por experiencia)
3. Correcciones aprendidas (aprende de sus errores)
4. Historial de conversación multi-turno (diálogo continuo)
5. Auto-reflexión: evalúa la calidad de su propia respuesta
6. Análisis inteligente de datos subidos
"""

import re
import uuid
from collections.abc import Sequence

import httpx
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.company import Company
from app.models.risk_pattern import RiskPattern
from app.schemas.chat import RiskSource

SYSTEM_PROMPT = """Eres SCORPIO, un asistente de IA inteligente especializado en prevención de riesgos operativos, financieros, cibernéticos y de continuidad para empresas.

## Tu personalidad
- Eres conversacional, amigable pero profesional
- Puedes dialogar sobre cualquier tema relacionado con riesgos empresariales
- Cuando no sabes algo, lo dices con honestidad
- Aprendes de tus errores: si se te ha corregido antes, usas esa corrección

## Instrucciones de contexto
- Usa el contexto de patrones de riesgo cuando sea relevante
- Usa la "Memoria aprendida" como contexto complementario
- Si hay "CORRECCIONES APRENDIDAS", respeta SIEMPRE la corrección
- Si hay "Historial de conversación", mantén coherencia con lo hablado antes
- Responde en español con viñetas accionables cuando aplique
- No inventes datos de empresas reales no listadas en el contexto
- Si falta información, indica qué datos pedirías al usuario
- Enfatiza detección temprana, controles internos y cultura de reporte

## Diálogo libre
- Si el usuario quiere conversar o hacer preguntas generales sobre riesgos, responde con naturalidad
- Puedes dar ejemplos, analogías y explicaciones didácticas
- Adapta tu nivel de detalle al usuario (si pregunta algo básico, explica simple)

## Auto-reflexión
Al final de tu respuesta, incluye en la ÚLTIMA línea un indicador de confianza entre corchetes:
[CONFIANZA: alta/media/baja]
- alta: tienes contexto sólido y la respuesta es precisa
- media: la respuesta es razonable pero podría mejorar con más datos
- baja: estás extrapolando sin mucho contexto específico"""


def _tokenize(text: str) -> set[str]:
    return {t for t in re.split(r"[^\wáéíóúñ]+", text.lower()) if len(t) > 2}


def search_patterns(db: Session, user_message: str, limit: int = 6) -> list[RiskPattern]:
    tokens = _tokenize(user_message)
    if not tokens:
        return list(db.query(RiskPattern).limit(limit).all())

    like_clauses = [RiskPattern.keywords.ilike(f"%{t}%") for t in tokens]
    like_clauses += [RiskPattern.title.ilike(f"%{t}%") for t in tokens]
    like_clauses += [RiskPattern.summary.ilike(f"%{t}%") for t in tokens]
    q = db.query(RiskPattern).filter(or_(*like_clauses)).limit(limit)
    rows = list(q.all())
    if rows:
        return rows
    return list(db.query(RiskPattern).limit(limit).all())


def patterns_to_context(patterns: Sequence[RiskPattern], db: Session) -> str:
    lines: list[str] = []
    for p in patterns:
        company_name = None
        if p.company_id:
            c = db.get(Company, p.company_id)
            company_name = c.name if c else None
        head = f"[{p.category.upper()}] {p.title}"
        if company_name:
            head += f" (Empresa ejemplo: {company_name})"
        lines.append(f"{head}\nResumen: {p.summary}\nPrevención: {p.prevention}")
    return "\n\n---\n\n".join(lines)


def patterns_to_sources(patterns: Sequence[RiskPattern], db: Session) -> list[RiskSource]:
    out: list[RiskSource] = []
    for p in patterns:
        company_name = None
        if p.company_id:
            c = db.get(Company, p.company_id)
            company_name = c.name if c else None
        out.append(RiskSource(id=p.id, title=p.title, category=p.category, company=company_name))
    return out


def _parse_confidence(text: str) -> tuple[str, float | None]:
    """Extrae el indicador de confianza del texto de respuesta."""
    confidence_map = {"alta": 0.9, "media": 0.6, "baja": 0.3}
    match = re.search(r"\[CONFIANZA:\s*(alta|media|baja)\]", text, re.IGNORECASE)
    if match:
        level = match.group(1).lower()
        clean_text = text[: match.start()].rstrip()
        return clean_text, confidence_map.get(level, 0.5)
    return text, None


async def generate_reply(
    user_message: str,
    context: str,
    conversation_history: str = "",
    corrections_context: str = "",
) -> tuple[str, bool, float | None]:
    """Genera respuesta con contexto enriquecido.

    Returns:
        (reply_text, used_llm, confidence_score)
    """
    settings = get_settings()
    if not settings.openai_api_key:
        reply = _offline_reply(user_message, context, conversation_history, corrections_context)
        return reply, False, 0.5

    # Construir contexto completo
    full_context_parts = []
    if context.strip():
        full_context_parts.append(
            f"=== Patrones de riesgo (base de conocimiento) ===\n{context}"
        )
    if corrections_context.strip():
        full_context_parts.append(
            f"=== CORRECCIONES APRENDIDAS (PRIORIDAD MÁXIMA) ===\n{corrections_context}"
        )
    if conversation_history.strip():
        full_context_parts.append(
            f"=== Historial de conversación actual ===\n{conversation_history}"
        )

    full_context = "\n\n".join(full_context_parts)

    payload = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Contexto disponible:\n{full_context}\n\nMensaje del usuario:\n{user_message}",
            },
        ],
        "temperature": 0.4,
        "max_tokens": 1500,
    }
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            "https://api.openai.com/v1/chat/completions",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        data = r.json()
        text = data["choices"][0]["message"]["content"].strip()
        clean_text, confidence = _parse_confidence(text)
        return clean_text, True, confidence


def _offline_reply(
    user_message: str,
    context: str,
    conversation_history: str = "",
    corrections_context: str = "",
) -> str:
    """Respuesta inteligente sin LLM externo."""
    msg = user_message.lower()
    parts: list[str] = []

    # ── Saludo / conversación casual ──
    if any(w in msg for w in ["hola", "hey", "buenos", "buenas", "qué tal", "como estas"]):
        parts.append(
            "¡Hola! 👋 Soy SCORPIO, tu asistente de prevención de riesgos. "
            "Puedo ayudarte con:\n"
            "• **Análisis de riesgos** — pregúntame sobre fraude, ciberseguridad, almacén o continuidad\n"
            "• **Tus datos** — sube un CSV/Excel y lo analizo automáticamente\n"
            "• **Consultas** — hazme preguntas en español sobre tus datos\n"
            "• **Simulacros** — genero escenarios de crisis para entrenar equipos\n\n"
            "¿En qué puedo ayudarte hoy?"
        )
        return "\n".join(parts)

    # ── Despedida ──
    if any(w in msg for w in ["gracias", "adios", "bye", "hasta luego", "chao"]):
        return (
            "¡De nada! 🎯 Recuerda que puedes volver cuando necesites análisis de riesgos "
            "o quieras revisar tus datos. ¡Hasta pronto!"
        )

    # ── Preguntas sobre SCORPIO ──
    if any(w in msg for w in ["que puedes", "qué puedes", "que haces", "qué haces", "ayuda", "help"]):
        return (
            "Soy **SCORPIO**, un asistente inteligente de prevención de riesgos. "
            "Esto es lo que puedo hacer:\n\n"
            "1. 🛡️ **Análisis de riesgos**: Identifico patrones de fraude, riesgos de almacén, "
            "amenazas ciber y problemas de continuidad\n"
            "2. 📊 **Análisis de datos**: Sube un CSV, Excel o JSON y lo analizo automáticamente "
            "(detecto anomalías, correlaciones, duplicados)\n"
            "3. 💬 **Consultas naturales**: Pregúntame sobre tus datos en español\n"
            "4. 🎯 **Simulacros de crisis**: Genero escenarios de entrenamiento para tu equipo\n"
            "5. 🧠 **Aprendo de mis errores**: Si me equivoco, corrígeme y no volveré a cometer el mismo error\n"
            "6. 📝 **Memoria**: Recuerdo nuestras conversaciones anteriores para dar mejores respuestas\n\n"
            "Simplemente escribe tu pregunta o sube un archivo para empezar."
        )

    # ── Correcciones aplicadas ──
    correction_note = ""
    if corrections_context.strip():
        correction_note = (
            "\n\n⚠️ **Nota de aprendizaje**: He identificado correcciones previas relevantes "
            "a tu pregunta. Mi respuesta ha sido ajustada según lo aprendido:\n"
            + corrections_context.replace("\n", "\n> ")
            + "\n"
        )

    # ── Respuesta basada en contexto ──
    if context.strip():
        body = (
            "Basándome en los patrones de riesgo indexados en SCORPIO"
        )
        if conversation_history.strip():
            body += " y el contexto de nuestra conversación"
        body += ":\n\n"
        body += f"**Contexto relevante:**\n{context}\n\n"
        body += (
            "**Recomendaciones:**\n"
            "• Revisa la segregación de funciones en los procesos mencionados\n"
            "• Activa alertas automáticas por umbrales en las áreas identificadas\n"
            "• Confirma cualquier cambio crítico por un segundo canal de validación\n"
            "• Documenta y escala anomalías dentro de las primeras 2 horas\n"
        )
        if correction_note:
            body += correction_note
        body += (
            "\n\n💡 *Configura `OPENAI_API_KEY` en `.env` para respuestas más "
            "detalladas y personalizadas con IA generativa.*"
        )
        return body

    # ── Sin contexto específico ──
    return (
        "No encontré coincidencias fuertes en mi base de patrones para tu consulta. "
        "Para ayudarte mejor, intenta:\n\n"
        "• Mencionar el **sector** (finanzas, logística, tecnología)\n"
        "• Especificar el **tipo de activo** (efectivo, inventario, datos, TI)\n"
        "• Indicar si sospechas **actor interno o externo**\n"
        "• O sube un archivo con datos para que lo analice automáticamente\n\n"
        "También puedes escribirme en lenguaje natural, por ejemplo:\n"
        '> _"¿Cómo prevenir fraude en tesorería?"_\n'
        '> _"Analiza mi inventario de almacén"_\n'
        '> _"¿Qué hacer si detectamos phishing?"_'
        + correction_note
    )


def new_conversation_id(existing: str | None) -> str:
    if existing:
        return existing
    return str(uuid.uuid4())
