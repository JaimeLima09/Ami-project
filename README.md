# AMI - Artificial Modular Intelligence

**AMI** is an advanced, autonomous, multimodal AI assistant designed to transcend traditional conversational chatbots. Built with a scalable microservices architecture, AMI acts as an intelligent project manager and local environment orchestrator, capable of executing code, manipulating files, analyzing visual data, and managing complex tasks through a native cross-platform interface.

Designed with a focus on privacy, extensibility, and local execution, AMI integrates a persistent memory ecosystem with powerful Large Language Models to deliver a seamless developer experience.

---

## 🌟 Key Features & Capabilities

### 1. Semantic Memory Engine (RAG)
- **Database:** Dockerized PostgreSQL.
- Implements Retrieval-Augmented Generation (RAG) to maintain robust short-term and long-term contextual memory, ensuring coherence across extensive sessions and projects.

### 2. Autonomous Host Integration (Sidecar Architecture)
- **Node.js Sidecar:** A lightweight local server that bridges the sandboxed backend with the host operating system (Windows/macOS/Linux) securely.
- **Project Management:** Enables AMI to autonomously read, write, and modify local files, initialize repositories, and execute terminal commands (e.g., `npm`, `git`, `python`).

### 3. Native Desktop Application
- Compiled as a standalone, high-performance binary using **Tauri** (Rust).
- Features a modern, Glassmorphism-inspired UI built with HTML5, CSS3, and Vanilla JavaScript.
- Supports real-time token streaming via Server-Sent Events (SSE) for fluid UX.

### 4. Multimodal Vision Processing
- Powered by high-speed APIs (e.g., Groq) and multimodal models (e.g., Qwen 3.6 27B / Llama 3.2 Vision).
- Supports drag-and-drop and clipboard paste for instant image analysis, architecture diagram interpretation, and visual UI debugging.

### 5. Developer-Centric UI Components
- **Terminal Drawer:** An integrated UI panel that automatically expands to display real-time `stdout` and `stderr` feeds when AMI executes background terminal commands.
- **Interactive Diff Viewer:** A smart modal that presents a side-by-side comparison of code changes before they are committed to disk, ensuring total user control over file modifications.
- **Global Search:** Instantly query past conversations and context through a dynamic sidebar.

### 6. Background Task Scheduler
- Built-in `cron` and timer support for scheduling automated background jobs, enabling proactive notifications and periodic environment maintenance.

### 7. Integrated Text-to-Speech (TTS)
- Utilizes native Web Speech APIs to deliver natural, accessible spoken responses, enhancing the conversational experience.

### 8. Dynamic Cognitive Routing
- **Latency Optimization:** Automatically routes standard conversational queries to ultra-fast, lightweight models.
- **Deep Reasoning:** Diverts complex logic, mathematics, and software architecture requests to heavy-duty reasoning models (e.g., Llama 3.3 70B) to maximize accuracy.

---

## 🏗️ System Architecture

The ecosystem is decoupled into three primary modules:

1. **Backend Orchestrator (FastAPI / Python)**
   - Deployed within a Docker container.
   - Handles PostgreSQL connections, LLM logic, Cognitive Routing, SSE streaming, and background task scheduling.
2. **Host Sidecar (Node.js)**
   - Runs natively on the host machine.
   - Exposes strictly controlled endpoints (`/read_file`, `/write_file`, `/execute`) to allow secure host-level operations.
3. **Frontend Client (Tauri / Web)**
   - Cross-platform desktop UI compiled to native binaries.
   - Manages state, visual components, TTS, and WebSocket/SSE connections.

---

## 🚀 Getting Started

### 1. Database & Backend
Ensure Docker is installed, then run from the root directory:
```bash
docker-compose up -d --build
```
This initializes the PostgreSQL database and starts the FastAPI backend on port `8000`.

### 2. Host Sidecar
To enable local file and terminal operations, start the Node.js sidecar natively:
```bash
cd host_sidecar
npm install
node index.js
```
The sidecar will run on `http://127.0.0.1:5000`.

### 3. Desktop Application (Tauri)
Requires Node.js and Tauri prerequisites (Rust, C++ build tools).
```bash
cd frontend

# Install UI dependencies
npm install

# Run in development mode
npx tauri dev

# Compile for production (creates a standalone executable)
npx tauri build
```

---

## 🔒 Security & Transparency
AMI is built with a "user-in-the-loop" philosophy:
- **Code Modifications:** Explicitly shown via the Diff Viewer.
- **Command Execution:** Transparently logged in the UI Terminal Drawer.
- **Local Control:** The Node.js Sidecar ensures file access is strictly limited to user-approved paths and environments.
