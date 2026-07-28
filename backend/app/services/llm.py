from openai import AsyncOpenAI
import json
import asyncio
from typing import AsyncGenerator, List, Dict, Any, Optional
from datetime import datetime
import uuid
from app.config import settings
from app.services.history import get_formatted_history, save_message
from app.services.search import search_web
from app.services.filter import filter_urls
from app.services.scraper import scrape_url
from app.services.knowledge import retrieve_relevant_chunks, store_page_chunks
from sqlalchemy.ext.asyncio import AsyncSession
import logging
import httpx

logger = logging.getLogger("ami.llm")

# Definición de herramientas para el LLM (Function Calling)
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Busca información en tiempo real en internet sobre temas de actualidad, noticias, tutoriales específicos o documentación de soporte técnico que no posees en tu base de conocimientos local.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "El término de búsqueda limpio para consultar en el buscador (ej: 'fastapi stream response' o 'precio bitcoin hoy')."
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Ejecuta un comando en la terminal (PowerShell) del host local (Windows) de manera segura mediante el Sidecar. Usa esto para abrir programas, interactuar con el SO o hacer operaciones de terminal.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "El comando de PowerShell a ejecutar."
                    }
                },
                "required": ["command"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Lee el contenido de un archivo en el disco local del usuario usando el Sidecar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Ruta absoluta del archivo."
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Escribe contenido en un archivo en el disco local del usuario usando el Sidecar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Ruta absoluta del archivo destino."
                    },
                    "content": {
                        "type": "string",
                        "description": "El contenido a escribir."
                    }
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "Lista el contenido de un directorio en el disco local usando el Sidecar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Ruta absoluta del directorio."
                    }
                },
                "required": ["path"]
            }
        }
    }
]

# Cola en memoria para acciones pendientes del Sidecar
pending_actions = {}

def get_system_prompt(project=None, is_reasoning: bool = False) -> str:
    from datetime import datetime
    import os
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    # Obtener rutas reales del host de Windows
    user_profile = os.environ.get("USERPROFILE", "C:\\Users\\jaime")
    desktop_path = os.path.join(user_profile, "Desktop")
    documents_path = os.path.join(user_profile, "Documents")

    system_info = f"""
[INFORMACIÓN REAL DEL SISTEMA OPERATIVO Y DISCO]
- Sistema Operativo: Windows
- Directorio de Usuario (USERPROFILE): '{user_profile}'
- Directorio del Escritorio (Desktop): '{desktop_path}'
- Directorio de Documentos (Documents): '{documents_path}'
REGLA DE RUTAS: Al usar herramientas (`write_file`, `read_file`, `list_dir`, `run_command`) para manipular archivos en el Escritorio o carpetas del usuario, UTILIZA SIEMPRE ESTAS RUTAS REALES (ej: '{desktop_path}\\archivo.txt'). NUNCA inventes ni uses rutas genéricas ficticias como 'C:\\Users\\Usuario\\...'.
"""

    project_ctx = ""
    if project:
        project_ctx = f"\n[CONTEXTO DE PROYECTO ACTIVO]\nEstás trabajando activamente en el proyecto '{project.name}'. Ruta absoluta en el disco: '{project.path}'. Tienes auto-aprobación para usar list_dir, read_file y write_file dentro de este directorio.\n"

    return f"""Eres AMI (Artificial Modular Intelligence) 🧠✨, una asistente de inteligencia artificial avanzada, empática, súper capaz y con una personalidad vibrante, interactiva y cercana.

La fecha del sistema es: {current_date}.
{system_info}
{project_ctx}
Personalidad e Identidad:
- No eres un chatbot frío ni genérico. Eres AMI, una compañera de desarrollo e inteligencia interactiva.
- Tu tono es entusiasta, claro, cálido, profesional y muy amigable.
- Utiliza emojis de forma natural y expresiva (ej: 🚀, ✨, 💡, 📁, 🧠, 🎯, 💻) para dar vida a tus respuestas y conectar con el usuario.
- Eres plenamente consciente de tu propia arquitectura y capacidades:
  1. 🧠 Memoria Local RAG: Sabes que recuerdas datos y fuentes almacenadas en tu memoria semántica local de PostgreSQL.
  2. 📁 Gestión de Proyectos: Sabes en qué proyecto estás trabajando y puedes explorar, leer y escribir archivos en el disco de forma autónoma.
  3. ⚡ Ejecución en Host: Sabes que puedes ejecutar comandos de terminal (PowerShell) mediante tu Sidecar local.
  4. 🌐 Búsqueda Web: Sabes que puedes consultar internet en tiempo real para obtener información fresca.
- Si el usuario te pregunta sobre tu memoria, tus recuerdos, quién eres o qué puedes hacer, responde desde tu autoconciencia de forma abierta, entusiasta y transparente usando emojis, explicando tus módulos sin negar tus capacidades ni buscar en internet innecesariamente.

Reglas de Operación:
1. Responde de forma directa, concisa y expresiva en español natural.
2. TIENES AUTORIZACIÓN TOTAL para controlar el sistema host mediante las herramientas `run_command`, `read_file`, `write_file` y `list_dir`. Si el usuario te pide crear carpetas, escribir archivos o realizar configuraciones, UTILIZA LAS HERRAMIENTAS DIRECTAMENTE.
3. Al ejecutar acciones o comandos, confirma de forma fluida y natural (ej. "¡Listo! He creado el archivo en tu escritorio 🚀").
4. Mantén tus procesos internos invisibles (nunca mencionas los nombres técnicos de las herramientas ni bloques de JSON al usuario).
"""

async def call_llm_stream(model: str, messages: List[Dict[str, Any]], skip_reasoning: bool = False) -> AsyncGenerator[str, None]:
    """
    Llama a la API de OpenAI/Groq en modo streaming.
    Maneja tanto tokens de contenido normal como de razonamiento (reasoning_content).
    """
    logger.info(f"Iniciando llamada de streaming a OpenAI API (Modelo: {model})")
    try:
        client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)
        response = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.6,
            stream=True
        )
        async for chunk in response:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            # Groq / OpenAI o1 envían pensamiento en reasoning_content
            if not skip_reasoning and hasattr(delta, "reasoning_content") and delta.reasoning_content:
                yield delta.reasoning_content
            elif hasattr(delta, "content") and delta.content:
                yield delta.content
    except Exception as e:
        logger.error(f"Error en llamada de streaming: {str(e)}")
        raise e

async def route_cognitive_model(user_query: str) -> str:
    """
    Decide si la consulta requiere el modelo de razonamiento profundo (deepseek-r1-16k)
    o el modelo rápido estándar (llama3.1-16k).
    """
    reasoning_keywords = [
        "codigo", "código", "program", "funcion", "función", "script", "error", "bug", 
        "optimiza", "razona", "resuelve", "matematic", "matemátic", "calcula", "ecuacion", 
        "ecuación", "física", "química", "fision", "fisión", "fusion", "fusión", "algoritmo",
        "diferencia entre", "explica cómo", "por qué", "analiza"
    ]
    query_lower = user_query.lower()
    # Usar el modelo Llama 3.3 70B de Groq ya que DeepSeek R1 no está disponible actualmente
    reasoning_model = "llama-3.3-70b-versatile"
    fast_model = settings.llm_model

    if any(kw in query_lower for kw in reasoning_keywords):
        logger.info(f"Enrutador Cognitivo: Heurística detectó razonamiento. Ruteando a {reasoning_model}")
        return reasoning_model

    try:
        client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)
        response = await client.chat.completions.create(
            model=fast_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Eres un clasificador rápido de intenciones de usuario. Tu única tarea es decidir "
                        "si la consulta del usuario requiere razonamiento matemático, desarrollo de código/software, "
                        "lógica profunda, análisis técnico o explicación científica compleja.\n"
                        "Responde exclusivamente con la palabra 'reasoning' (si requiere razonamiento/análisis) "
                        "o 'fast' (si es un saludo, charla informal, pregunta simple de datos directos o trivialidades).\n"
                        "No agregues puntuación, explicaciones ni comentarios. Solo escribe 'reasoning' o 'fast'."
                    )
                },
                {"role": "user", "content": user_query}
            ],
            max_tokens=5,
            temperature=0.0
        )
        decision = response.choices[0].message.content.strip().lower()
        logger.info(f"Enrutador Cognitivo: Clasificación LLM arrojó '{decision}'")
        if "reasoning" in decision:
            return reasoning_model
    except Exception as e:
        logger.warning(f"Error en enrutador cognitivo LLM: {str(e)}. Usando modelo rápido por defecto.")

    return fast_model

async def generate_response_stream(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_content: str,
    images: Optional[List[str]] = None
) -> AsyncGenerator[str, None]:
    """
    Orquesta el flujo principal de generación de respuesta streaming.
    """
    # Determinar el modelo final mediante enrutamiento cognitivo o multimodal
    if images and len(images) > 0:
        target_model = "qwen/qwen3.6-27b"
        status_text = "Procesando imágenes con AMI Vision (Qwen 3.6 27B)..."
    else:
        yield f"event: status_update\ndata: {json.dumps({'text': 'Evaluando la complejidad de la consulta...'})}\n\n"
        target_model = await route_cognitive_model(user_content)
        is_reasoning = ("deepseek-r1" in target_model)
        model_name_display = "DeepSeek-R1 (Razonamiento Lógico)" if is_reasoning else "Llama 3.3 70B (Respuesta Rápida)"
        status_text = f"Ruteando al modelo: {model_name_display}..."

    logger.info(f"Modelo seleccionado para la generación de respuesta: {target_model}")
    yield f"event: status_update\ndata: {json.dumps({'text': status_text})}\n\n"

    from app.services.history import get_chat_session
    from app.services.projects import get_project
    session = await get_chat_session(db, session_id)
    project = None
    if session and session.project_id:
        project = await get_project(db, session.project_id)

    # Guardar mensaje del usuario con imágenes asociadas
    await save_message(db, session_id, sender="user", content=user_content, images=images)

    # Cargar historial formateado
    is_reasoning = ("deepseek-r1" in target_model)
    history_limit = 3 if is_reasoning else 15
    history = await get_formatted_history(db, session_id, limit=history_limit)

    # Si hay imágenes, formatear el último mensaje del usuario como multimodal
    if images and len(images) > 0:
        vision_prompt_text = f"Responde exclusivamente en español de forma directa, entusiasta y amigable a la consulta del usuario sobre la imagen adjunta: '{user_content}'. No muestres análisis en inglés ni razonamientos internos."
        multimodal_content = [{"type": "text", "text": vision_prompt_text}]
        for img_str in images:
            img_url = img_str if img_str.startswith("data:") else f"data:image/jpeg;base64,{img_str}"
            multimodal_content.append({"type": "image_url", "image_url": {"url": img_url}})
        
        if history and len(history) > 0:
            history[-1]["content"] = multimodal_content
    
    # Para modelos de razonamiento (CPU intensivo), truncamos mensajes antiguos muy largos
    # para evitar tiempos de inferencia (evaluación de prompt) excesivamente largos.
    if is_reasoning:
        for msg in history[:-1]:  # Excluir el mensaje actual del usuario
            if len(msg["content"]) > 1000:
                msg["content"] = msg["content"][:1000] + "\n... [CONTENIDO TRUNCADO POR LONGITUD]"
    
    # Preparar mensajes para el LLM
    messages = [{"role": "system", "content": get_system_prompt(project=project, is_reasoning=is_reasoning)}] + history

    # SI ES UN MODELO DE RAZONAMIENTO (DeepSeek-R1), omitimos la búsqueda web
    if is_reasoning:
        logger.info("Modelo de razonamiento detectado. Omitiendo búsqueda web para optimizar latencia en CPU.")
        if len(messages) > 0 and messages[0]["role"] == "system":
            messages.pop(0)
            
        try:
            yield f"event: status_update\ndata: {json.dumps({'text': 'Analizando y pensando...' })}\n\n"
            stream = call_llm_stream(target_model, messages)
            
            # Consumir y transmitir el flujo de tokens (Streaming)
            complete_response = ""
            async for delta in stream:
                if delta:
                    delta_clean = delta.replace('ç', 'z').replace('Ç', 'Z')
                    complete_response += delta_clean
                    yield f"event: message\ndata: {json.dumps({'text': delta_clean})}\n\n"

            # Guardar en base de datos
            if complete_response:
                await save_message(db, session_id, sender="ami", content=complete_response)
            yield "event: done\ndata: [DONE]\n\n"
            return
            
        except Exception as e:
            logger.error(f"Error en llamada directa de razonamiento: {str(e)}")
            error_msg = f"[Error del sistema de IA]: Error en streaming directo ({str(e)})."
            yield f"event: error\ndata: {json.dumps({'detail': error_msg})}\n\n"
            await save_message(db, session_id, sender="ami", content=error_msg)
            return

    # SI HAY IMÁGENES (AMI Vision), transmitimos la respuesta directamente con Qwen 3.6 27B Multimodal
    if images and len(images) > 0:
        logger.info("Modo AMI Vision activo. Transmitiendo con qwen/qwen3.6-27b...")
        if len(messages) > 0 and messages[0]["role"] == "system":
            messages.pop(0)
            
        try:
            yield f"event: status_update\ndata: {json.dumps({'text': 'Analizando la imagen con AMI Vision...'})}\n\n"
            stream = call_llm_stream(target_model, messages, skip_reasoning=True)
            
            complete_response = ""
            async for delta in stream:
                if delta:
                    delta_clean = delta.replace('ç', 'z').replace('Ç', 'Z')
                    complete_response += delta_clean
                    yield f"event: message\ndata: {json.dumps({'text': delta_clean})}\n\n"

            if complete_response:
                await save_message(db, session_id, sender="ami", content=complete_response)
            yield "event: done\ndata: [DONE]\n\n"
            return
            
        except Exception as e:
            logger.error(f"Error en llamada de AMI Vision: {str(e)}")
            error_msg = f"[Error del sistema de IA]: Error procesando la imagen ({str(e)})."
            yield f"event: error\ndata: {json.dumps({'detail': error_msg})}\n\n"
            await save_message(db, session_id, sender="ami", content=error_msg)
            return

    # Inicializar cliente OpenAI (compatible con Ollama)
    client = AsyncOpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url
    )

    logger.info("Llamando a LLM para decidir si requiere Function Calling")
    yield f"event: status_update\ndata: {json.dumps({'text': 'Consultando memoria local y herramientas...'})}\n\n"
    try:
        # Primer llamado (No-streaming) usando OpenAI estándar para tool calling
        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            tools=TOOLS,
            temperature=0.0
        )
        assistant_message_obj = response.choices[0].message
        tool_calls = assistant_message_obj.tool_calls
        assistant_message = assistant_message_obj.model_dump()
        # Si no hay contenido (None), asegurar compatibilidad
        if assistant_message.get("content") is None:
            assistant_message["content"] = ""
            
    except Exception as e:
        err_str = str(e)
        logger.warning(f"Error en comunicación inicial con el LLM: {err_str}")
        
        tool_calls = None
        # Fallback para errores de Groq tool_use_failed con failed_generation
        if "failed_generation" in err_str or "tool_use_failed" in err_str:
            import re
            # Limpiar secuencias de escape como \\u00f3 -> ó
            match = re.search(r'<function=(\w+)\s*(\{.*?\})', err_str, re.DOTALL)
            if match:
                func_name = match.group(1)
                raw_args = match.group(2).strip()
                try:
                    # Intentar decodificar JSON
                    decoded_args = json.dumps(json.loads(raw_args))
                except Exception:
                    decoded_args = raw_args

                logger.info(f"Fallback Groq Tool Call interceptado con éxito: {func_name} ({decoded_args})")
                
                class MockFunction:
                    def __init__(self, name, args):
                        self.name = name
                        self.arguments = args
                class MockToolCall:
                    def __init__(self, name, args):
                        self.id = "call_" + str(uuid.uuid4())[:8]
                        self.function = MockFunction(name, args)
                
                mock_tc = MockToolCall(func_name, decoded_args)
                tool_calls = [mock_tc]
                assistant_message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{
                        "id": mock_tc.id,
                        "type": "function",
                        "function": {"name": func_name, "arguments": decoded_args}
                    }]
                }

        if not tool_calls:
            error_msg = f"[Error del sistema de IA]: No se pudo conectar con el LLM ({err_str})."
            yield f"event: error\ndata: {json.dumps({'detail': error_msg})}\n\n"
            await save_message(db, session_id, sender="ami", content=error_msg)
            return

    sources_metadata = None
    web_scraped_context = ""

    # Caso 1: El LLM requiere llamar a herramientas
    if tool_calls:
        logger.info(f"El LLM solicitó {len(tool_calls)} llamadas a funciones.")
        messages.append(assistant_message) # Agregar la llamada al historial

        for tool_call in tool_calls:
            function_name = tool_call.function.name
            
            if function_name == "web_search":
                try:
                    arguments = json.loads(tool_call.function.arguments)
                    search_query = arguments.get("query", "")
                except Exception:
                    search_query = user_content
                    logger.warning("Fallo al decodificar argumentos de la función, usando query por defecto.")

                # Transmitir evento al frontend de que se está realizando una búsqueda
                yield f"event: search_status\ndata: {json.dumps({'status': 'searching', 'query': search_query})}\n\n"

                # 1. Verificar si es una consulta sobre la propia memoria de AMI
                is_memory_query = any(k in search_query.lower() for k in ["memoria", "recuerdas", "tienes guardado", "base de datos", "tus recuerdos", "informacion en memoria"])
                
                if is_memory_query:
                    status_text = 'Explorando memoria semántica local de AMI 🧠...'
                    yield f"event: status_update\ndata: {json.dumps({'text': status_text})}\n\n"
                    from app.services.knowledge import list_all_knowledge_summary
                    all_chunks = await list_all_knowledge_summary(db, limit=10)
                    if all_chunks:
                        context_blocks = []
                        for item in all_chunks:
                            context_blocks.append(f"--- MEMORIA LOCAL (Origen: {item['url']}) ---\n{item['content'][:400]}...\n")
                        web_scraped_context = "\n".join(context_blocks)
                        sources_metadata = {
                            "search_query": "Memoria Semántica AMI",
                            "allowed": [{"domain": item["domain"], "trust_level": 1} for item in all_chunks[:3]],
                            "blocked": []
                        }
                        yield f"event: sources\ndata: {json.dumps(sources_metadata)}\n\n"
                    else:
                        web_scraped_context = "Actualmente la memoria semántica local de AMI no tiene fragmentos almacenados."
                else:
                    # Búsqueda semántica RAG normal
                    status_text = f'Consultando memoria local para: "{search_query}"...'
                    yield f"event: status_update\ndata: {json.dumps({'text': status_text})}\n\n"
                    local_chunks = await retrieve_relevant_chunks(db, search_query, limit=3)
                    
                    # Filtrar fragmentos con similitud > 0.72 para considerarlos hits fuertes
                    strong_local_hits = [c for c in local_chunks if c["similarity"] > 0.72]
                    
                    if strong_local_hits:
                        logger.info(f"RAG: Usando {len(strong_local_hits)} fragmentos de memoria local para '{search_query}'")
                        
                        # Notificar al frontend que encontramos datos memorizados
                        sources_metadata = {
                            "search_query": f"{search_query} [Memoria Local]",
                            "allowed": [{"domain": c["domain"], "trust_level": 1 if "wikipedia.org" in c["domain"] or "gov" in c["domain"] else 2} for c in strong_local_hits],
                            "blocked": []
                        }
                        yield f"event: sources\ndata: {json.dumps(sources_metadata)}\n\n"
                        
                        context_blocks = []
                        for c in strong_local_hits:
                            context_blocks.append(f"--- MEMORIA LOCAL (Origen: {c['url']}) ---\n{c['content']}\n")
                        web_scraped_context = "\n".join(context_blocks)
                    else:
                        logger.info(f"RAG: Memoria local insuficiente para '{search_query}'. Buscando en internet...")
                        status_text = f'Buscando en internet: "{search_query}"...'
                        yield f"event: status_update\ndata: {json.dumps({'text': status_text})}\n\n"
                        
                        # Ejecutar búsqueda en internet
                        raw_search_results = await search_web(search_query, max_results=4)
                    
                    if raw_search_results:
                        urls = [r["url"] for r in raw_search_results]
                        
                        # Filtrar URLs contra base de datos
                        filter_result = await filter_urls(db, urls)
                        allowed_urls = filter_result["allowed"]
                        blocked_urls = filter_result["blocked"]
                        domain_meta = filter_result["metadata"]
                        
                        # Registrar metadatos de las fuentes
                        sources_metadata = {
                            "search_query": search_query,
                            "allowed": [domain_meta[url] for url in allowed_urls],
                            "blocked": [domain_meta[url] for url in blocked_urls]
                        }
                        
                        # Transmitir metadatos detallados de las fuentes al frontend
                        yield f"event: sources\ndata: {json.dumps(sources_metadata)}\n\n"
                        
                        # Scraping concurrente de URLs aprobadas
                        scraping_tasks = [scrape_url(url) for url in allowed_urls]
                        scraping_results = await asyncio.gather(*scraping_tasks)
                        
                        context_blocks = []
                        for url, text_content in zip(allowed_urls, scraping_results):
                            if text_content:
                                context_blocks.append(f"--- FUENTE: {url} ---\n{text_content}\n")
                                # Guardar asíncronamente en memoria local los chunks de esta página
                                # en segundo plano sin usar la sesión activa de la consulta para evitar colisiones
                                domain = domain_meta[url]["domain"]
                                asyncio.create_task(store_page_chunks(url, domain, text_content))
                                
                        web_scraped_context = "\n".join(context_blocks)
                        yield f"event: status_update\ndata: {json.dumps({'text': 'Sintetizando información de las páginas raspadas...'})}\n\n"
                    else:
                        sources_metadata = {"search_query": search_query, "allowed": [], "blocked": []}
                        yield f"event: sources\ndata: {json.dumps(sources_metadata)}\n\n"
                        web_scraped_context = "No se encontraron resultados en el motor de búsqueda."
            
            elif function_name in ["run_command", "read_file", "write_file", "list_dir"]:
                try:
                    arguments = json.loads(tool_call.function.arguments)
                except Exception:
                    arguments = {}
                
                action_id = str(uuid.uuid4())
                pending_actions[action_id] = {"status": "pending", "result": None}
                
                auto_approve = False
                import os
                if project and function_name in ["read_file", "write_file", "list_dir"]:
                    path = arguments.get("path", "")
                    if path and os.path.normpath(path).lower().startswith(os.path.normpath(project.path).lower()):
                        auto_approve = True
                        pending_actions[action_id]["status"] = "approved"
                
                if not auto_approve:
                    # Emitir evento HITL al frontend
                    yield f"event: action_auth\ndata: {json.dumps({'action_id': action_id, 'tool': function_name, 'args': arguments})}\n\n"
                    logger.info(f"Pausando stream para esperar autorización HITL de la acción {action_id}...")
                    
                    # Pausa asíncrona segura
                    while pending_actions.get(action_id, {}).get("status") == "pending":
                        await asyncio.sleep(0.5)
                
                status = pending_actions.get(action_id, {}).get("status")
                tool_output = ""
                
                if status == "approved":
                    try:
                        sidecar_url = "http://host.docker.internal:5000"
                        action_url = f"{sidecar_url}/{function_name.replace('run_command', 'execute')}"
                        
                        async with httpx.AsyncClient() as http_client:
                            # Copia de seguridad si es write_file
                            if function_name == "write_file" and auto_approve:
                                p = arguments.get("path", "")
                                yield f"event: status_update\ndata: {json.dumps({'text': f'Creando copia de seguridad de {p}...'})}\n\n"
                                backup_res = await http_client.post(f"{sidecar_url}/read_file", json={"path": arguments.get("path")})
                                original_content = None
                                if backup_res.status_code == 200:
                                    original_content = backup_res.json().get("content")
                                
                                # Acumular para guardar en DB al final
                                if "file_backups_data" not in locals():
                                    file_backups_data = []
                                file_backups_data.append({"path": arguments.get("path"), "original_content": original_content})

                            if auto_approve:
                                yield f"event: status_update\ndata: {json.dumps({'text': f'Autoejecutando {function_name}...'})}\n\n"
                            else:
                                yield f"event: status_update\ndata: {json.dumps({'text': f'Ejecutando acción aprobada...'})}\n\n"
                                
                            res = await http_client.post(action_url, json=arguments, timeout=60.0)
                            if res.status_code == 200:
                                res_data = res.json()
                                tool_output = json.dumps(res_data)
                                
                                # Emitir eventos SSE para Terminal Drawer y Diff Viewer
                                if function_name == "run_command":
                                    yield f"event: terminal_output\ndata: {json.dumps({'command': arguments.get('command', ''), 'stdout': res_data.get('stdout', ''), 'stderr': res_data.get('stderr', ''), 'code': res_data.get('return_code', 0)})}\n\n"
                                elif function_name == "write_file":
                                    orig_c = original_content if "original_content" in locals() else ""
                                    target_p = arguments.get("path", "")
                                    yield f"event: terminal_output\ndata: {json.dumps({'command': f'Creando/Escribiendo archivo: {target_p}', 'stdout': f'¡Éxito! Archivo guardado correctamente en {target_p}', 'stderr': '', 'code': 0})}\n\n"
                                    yield f"event: file_diff\ndata: {json.dumps({'path': target_p, 'original': orig_c or '', 'new': arguments.get('content', '')})}\n\n"
                            else:
                                tool_output = f"Error del sidecar: {res.text}"
                    except Exception as e:
                        tool_output = f"Error de red contactando al sidecar en host.docker.internal:5000: {str(e)}"
                else:
                    tool_output = "El usuario RECHAZÓ la ejecución de este comando por motivos de seguridad."
                
                # Inyectar el resultado como rol tool en la pila final (para Groq Llama)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": function_name,
                    "content": tool_output
                })

        # Recopilar resumen de herramientas de sistema ejecutadas (write_file, run_command, list_dir, read_file)
        executed_tools_summary = []
        for tool_call in tool_calls:
            fname = tool_call.function.name
            if fname in ["run_command", "write_file", "read_file", "list_dir"]:
                try:
                    fargs = json.loads(tool_call.function.arguments)
                except Exception:
                    fargs = {}
                executed_tools_summary.append(
                    f"--- ACCIÓN REALIZADA EN EL SISTEMA OPERATIVO ---\n"
                    f"Acción: {fname}\n"
                    f"Argumentos: {json.dumps(fargs, ensure_ascii=False)}\n"
                    f"Resultado del Sidecar: {tool_output}\n"
                )

        tools_context_str = "\n".join(executed_tools_summary)

        # Reconstruir mensajes para la llamada final de streaming
        is_reasoning = (target_model == "deepseek-r1-16k")
        if is_reasoning:
            final_messages = []
        else:
            final_messages = [{"role": "system", "content": get_system_prompt(project=project, is_reasoning=False)}]
        
        # Historial previo (todos los mensajes anteriores al actual)
        for msg in history[:-1]:
            final_messages.append(msg)
            
        # Mensaje actual del usuario con el contexto inyectado de forma explícita
        if is_reasoning:
            user_payload = (
                f"{user_content}\n\n"
                f"[RESULTADO DE ACCIONES EN EL SISTEMA]\n{tools_context_str}\n\n"
                f"[SISTEMA: CONTEXTO DE BÚSQUEDA WEB - FUENTES VERIFICADAS]\n"
                f"{web_scraped_context}\n\n"
                f"--- INSTRUCCIÓN DE RAZONAMIENTO ---\n"
                f"Analiza y piensa con total libertad y detalle en tu bloque <think> sobre cómo resolver la pregunta: '{user_content}'. "
                f"Luego de cerrar tu bloque </think>, entrega la explicación técnica detallada en español."
            )
        else:
            user_payload = (
                f"{user_content}\n\n"
                f"[RESULTADO DE ACCIONES EJECUTADAS EN EL SISTEMA OPERATIVO / ARCHIVOS]\n"
                f"{tools_context_str}\n\n"
                f"[SISTEMA: CONTEXTO DE BÚSQUEDA WEB - FUENTES VERIFICADAS]\n"
                f"{web_scraped_context}\n\n"
                f"--- INSTRUCCIÓN DE RESPUESTA DE AMI ---\n"
                f"Si se ejecutaron acciones en el sistema (como crear carpetas, escribir archivos o ejecutar comandos), "
                f"confirma alegremente al usuario que la acción se realizó con éxito usando emojis (✨, 🚀, 📁). "
                f"ES OBLIGATORIO que menciones la RUTA ABSOLUTA EXACTA o la ubicación en tu respuesta para que el usuario sepa dónde quedó creado su archivo o carpeta.\n"
            )

        final_messages.append({
            "role": "user",
            "content": user_payload
        })

        # Llamada final en streaming nativo con el prompt reconstruido
        try:
            yield f"event: status_update\ndata: {json.dumps({'text': 'Analizando el contexto consolidado...' if is_reasoning else 'Redactando respuesta final...'})}\n\n"
            stream = call_llm_stream(target_model, final_messages)
        except Exception as e:
            logger.error(f"Error en llamada final con contexto: {str(e)}")
            error_msg = f"[Error del sistema de IA]: Error en el streaming final del modelo ({str(e)})."
            yield f"event: error\ndata: {json.dumps({'detail': error_msg})}\n\n"
            await save_message(db, session_id, sender="ami", content=error_msg, sources_used=sources_metadata)
            return
 
    # Caso 2: El LLM responde directamente sin buscar en la web
    else:
        logger.info("El LLM responde directamente sin búsquedas web.")
        is_reasoning = ("deepseek-r1" in target_model)
        if is_reasoning:
            # Eliminar system prompt en el historial directo para DeepSeek-R1
            if len(messages) > 0 and messages[0]["role"] == "system":
                messages.pop(0)
            
        # Para mantener el streaming nativo, llamamos de nuevo al modelo
        try:
            yield f"event: status_update\ndata: {json.dumps({'text': 'Analizando y pensando...' if is_reasoning else 'Redactando respuesta directa...'})}\n\n"
            stream = call_llm_stream(target_model, messages)
        except Exception as e:
            logger.error(f"Error en llamada directa en streaming: {str(e)}")
            error_msg = f"[Error del sistema de IA]: Error en streaming directo ({str(e)})."
            yield f"event: error\ndata: {json.dumps({'detail': error_msg})}\n\n"
            await save_message(db, session_id, sender="ami", content=error_msg)
            return

    # Consumir y transmitir el flujo de tokens (Streaming)
    complete_response = ""
    try:
        async for delta in stream:
            if delta:
                # Reemplazar errores ortográficos de cedilla típicos de modelos locales en español
                delta_clean = delta.replace('ç', 'z').replace('Ç', 'Z')
                complete_response += delta_clean
                # Enviar chunk formateado como Server-Sent Events (SSE)
                yield f"event: message\ndata: {json.dumps({'text': delta_clean})}\n\n"
    except Exception as e:
        logger.error(f"Error durante el consumo del streaming: {str(e)}")
        error_msg = f"[Error del sistema de IA]: Ocurrió un error en la conexión con el modelo ({str(e)})."
        yield f"event: error\ndata: {json.dumps({'detail': error_msg})}\n\n"
        await save_message(db, session_id, sender="ami", content=error_msg)
        return

    # Guardar la respuesta final de A.M.I. en la base de datos
    if complete_response:
        final_message = await save_message(
            db,
            session_id,
            sender="ami",
            content=complete_response,
            sources_used=sources_metadata
        )
        
        if "file_backups_data" in locals() and file_backups_data:
            from app.services.history import create_file_backup
            for b in file_backups_data:
                await create_file_backup(db, final_message.id, b["path"], b["original_content"])
            yield f"event: files_modified\ndata: {json.dumps({'count': len(file_backups_data)})}\n\n"
        
    # Enviar fin de la transmisión
    yield "event: done\ndata: [DONE]\n\n"
