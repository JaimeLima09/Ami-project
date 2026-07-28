# AMI - Artificial Modular Intelligence

AMI es un asistente virtual avanzado, autónomo y multimodal diseñado para ir más allá del chat conversacional. Evolucionando desde un motor RAG con memoria local, AMI ahora funciona como un potente sistema de gestión de proyectos, capaz de controlar el entorno local, ejecutar código, ver y analizar imágenes, e interactuar fluidamente mediante una aplicación de escritorio nativa multiplataforma.

El sistema está orquestado mediante un ecosistema distribuido (Docker para el cerebro backend, Node.js para la ejecución segura en host, y Tauri para la aplicación de escritorio) diseñado con un enfoque estricto en privacidad, ejecución local y escalabilidad.

---

## 🌟 Características Principales y Capacidades

### 1. Memoria Semántica RAG (Local)
- **Base de Datos:** PostgreSQL en Docker.
- AMI recuerda el historial a largo y corto plazo mediante almacenamiento persistente, inyectando el contexto de conversaciones y fuentes pasadas para mantener coherencia en sesiones largas.

### 2. Gestión de Proyectos y Ejecución Autónoma (Sidecar)
- **Node.js Host Sidecar:** AMI cuenta con un servidor ligero local (Sidecar) que le permite salir de su entorno Docker para interactuar de forma segura con el sistema operativo anfitrión (Windows).
- **Operaciones de Archivos:** AMI puede crear carpetas, leer código, y escribir o modificar archivos directamente en el disco.
- **Ejecución de Comandos:** Mediante la ejecución de PowerShell, AMI puede inicializar proyectos (`npx`, `git`, `npm`), instalar dependencias y gestionar servidores.

### 3. Aplicación de Escritorio Nativa (Tauri)
- Interfaz gráfica moderna, elegante y fluida compilada como `.exe` nativo usando **Tauri**.
- Desarrollada con HTML, CSS (Glassmorphism/Dark Mode) y Vanilla JS.
- UI Responsiva con soporte de WebSockets y Server-Sent Events (SSE) para renderizado en streaming carácter por carácter.

### 4. AMI Vision (Capacidades Multimodales)
- Integración profunda con el modelo **Qwen 3.6 27B Multimodal** (vía API de Groq).
- AMI puede "ver" y describir imágenes arrastradas y soltadas (Drag & Drop), seleccionadas manualmente, o pegadas desde el portapapeles.
- El modelo analiza diagramas, fotos y código en pantalla, filtrando automáticamente el "razonamiento interno" para dar una respuesta limpia y amigable en español.

### 5. Consola de Terminal Integrada (Terminal Drawer)
- **Feed en Tiempo Real:** Cada vez que AMI ejecuta comandos en el anfitrión (o crea/modifica archivos), una consola oculta se expande en la interfaz gráfica.
- Visualización en tiempo real de los flujos de `stdout` y `stderr` a través de SSE, permitiendo al usuario observar el trabajo en segundo plano de la IA.

### 6. Visor de Diferenciales (Diff Viewer)
- Un modal inteligente que se dispara cada vez que AMI edita código existente.
- Muestra una comparación de código lado a lado (estilo GitHub / VS Code) destacando en rojo las eliminaciones y en verde las adiciones, asegurando total transparencia antes de confirmar cambios.

### 7. Tareas Programadas y Temporizadores (Scheduled Tasks)
- Sistema Backend con soporte de tareas `cron` y temporizadores de un solo uso.
- Permite a AMI ejecutar procesos en segundo plano, recordar eventos, y enviar notificaciones proactivas sin interacción directa del usuario.

### 8. Búsqueda Global en Tiempo Real (Sidebar)
- Una barra lateral dinámica que permite buscar palabras clave o conceptos dentro del historial de todas las conversaciones pasadas de forma instantánea.

### 9. Síntesis de Voz Femenina (TTS)
- Respuestas habladas utilizando el motor local de síntesis de voz del sistema (Web Speech API).
- Filtros estrictos para asegurar un timbre de voz femenino en español y eliminación automática de emojis/caracteres invisibles para una dicción perfecta.

### 10. Enrutador Cognitivo (Cognitive Routing)
- **Modelo Rápido:** Para charlas ligeras y saludos.
- **Modelo de Razonamiento Profundo:** Si la consulta involucra código, física, matemáticas o lógica, AMI enruta la petición de manera invisible a un modelo de alto calibre (**Llama 3.3 70B** u otros motores de razonamiento) optimizando latencia vs. capacidad.

---

## 🏗️ Arquitectura del Sistema

El ecosistema se divide en 3 módulos principales:

1. **Backend Orquestador (FastAPI / Python)**
   - Desplegado en contenedor Docker (`ami_backend`).
   - Gestiona conexiones a la DB PostgreSQL.
   - Procesa la lógica LLM, Streaming SSE, ruteo multimodal, y mantiene el motor de tareas programadas.
2. **Host Sidecar (Node.js)**
   - Se ejecuta directamente en el sistema anfitrión (Windows, puerto `5000`).
   - Expone endpoints estrictamente controlados (`/read_file`, `/write_file`, `/execute`) para permitir que la IA realice cambios físicos en la máquina del usuario.
3. **Frontend Cliente (Tauri / HTML5)**
   - UI de escritorio (HTML/CSS/JS) compilada a binario para Windows (`.exe`).
   - Contiene la lógica de captura visual (portapapeles), TTS, y WebSockets/SSE.

---

## 🚀 Guía de Instalación y Despliegue

### 1. Iniciar la Base de Datos y el Backend
Debes tener Docker instalado. Desde la raíz del proyecto, ejecuta:
```bash
docker-compose up -d --build
```
Esto levantará la instancia de PostgreSQL y el backend en el puerto `8000`. La tabla `images` y migraciones se aplican automáticamente al arrancar.

### 2. Iniciar el Host Sidecar
Para que AMI pueda interactuar con tu disco y consola, debes ejecutar el Sidecar de forma nativa:
```bash
cd host_sidecar
npm install
node index.js
```
El sidecar se levantará en `http://127.0.0.1:5000`.

### 3. Ejecutar o Compilar la App de Escritorio (Tauri)
Debes tener Node.js y las herramientas de desarrollo de Tauri instaladas (Rust, build tools de C++).
```bash
cd frontend

# Para instalar dependencias del entorno de UI:
npm install

# Para arrancar la app en modo desarrollo:
npx tauri dev

# Para compilar el instalador final .exe (Producción):
npx tauri build
```
El instalador compilado se guardará en `frontend/src-tauri/target/release/bundle/nsis/`.

---

## 🔒 Privacidad y Control
AMI opera bajo un estricto protocolo de transparencia. 
- Todo el código modificado muestra una **Vista de Diferenciales (Diff)**.
- La ejecución de comandos abre la **Consola de Terminal**.
- Ningún archivo se elimina o modifica masivamente sin registrarse en los eventos visuales del usuario.
