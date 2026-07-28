// Motor de JavaScript - A.M.I. Frontend Orchestrator

const API_URL = "http://127.0.0.1:8000";
let activeSessionId = null;
let activeProjectId = null;
let isStreaming = false;

// Elementos del DOM
const sidebar = document.getElementById("sidebar");
const toggleSidebarBtn = document.getElementById("toggle-sidebar-btn");
const newChatBtn = document.getElementById("new-chat-btn");

// Elementos del Modal HITL
const hitlOverlay = document.getElementById("hitl-overlay");
const hitlToolName = document.getElementById("hitl-tool-name");
const hitlCommandText = document.getElementById("hitl-command-text");
const hitlApproveBtn = document.getElementById("hitl-approve-btn");
const hitlRejectBtn = document.getElementById("hitl-reject-btn");
let pendingActionId = null;
const sessionTitleDisplay = document.getElementById("session-title-display");
const statusIndicator = document.getElementById("status-indicator");
const chatArea = document.getElementById("chat-area");
const messagesList = document.getElementById("messages-list");
const welcomeBox = document.getElementById("welcome-box");
const sessionsList = document.getElementById("sessions-list");
const searchStatusBox = document.getElementById("search-status-box");
const searchStatusText = document.getElementById("search-status-text");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const sendBtn = document.getElementById("send-btn");

// Elementos de Proyectos
const projectsList = document.getElementById("projects-list");
const activeProjectBadge = document.getElementById("active-project-badge");
const activeProjectName = document.getElementById("active-project-name");
const addProjectBtn = document.getElementById("add-project-btn");
const projectModalOverlay = document.getElementById("project-modal-overlay");
const projectCancelBtn = document.getElementById("project-cancel-btn");
const projectSaveBtn = document.getElementById("project-save-btn");
const projectNameInput = document.getElementById("project-name-input");
const projectPathInput = document.getElementById("project-path-input");
const pickFolderBtn = document.getElementById("pick-folder-btn");

// Inicialización de la Aplicación
document.addEventListener("DOMContentLoaded", () => {
    checkBackendHealth();
    loadProjects();
    loadSessions();
    setupEventListeners();
});

// Comprobar estado de salud de la API
async function checkBackendHealth() {
    try {
        const res = await fetch(`${API_URL}/health`);
        const data = await res.json();
        if (data.status === "healthy") {
            statusIndicator.innerHTML = '<span class="status-dot"></span> API ONLINE';
            statusIndicator.className = "status-indicator online";
        } else {
            setOfflineStatus();
        }
    } catch (e) {
        setOfflineStatus();
    }
}

function setOfflineStatus() {
    statusIndicator.innerHTML = '<span class="status-dot" style="background-color: #ef4444; box-shadow: 0 0 8px #ef4444;"></span> API OFFLINE';
    statusIndicator.className = "status-indicator offline";
}

// Configurar escuchadores de eventos del DOM
function setupEventListeners() {
    // Alternar barra lateral en móviles
    toggleSidebarBtn.addEventListener("click", () => {
        sidebar.classList.toggle("active");
    });

    // Nueva conversación
    newChatBtn.addEventListener("click", () => {
        resetChatState();
        if (window.innerWidth <= 768) {
            sidebar.classList.remove("active");
        }
    });

    // Enviar formulario (Click en botón o Ctrl+Enter)
    chatForm.addEventListener("submit", (e) => {
        e.preventDefault();
        handleMessageSubmit();
    });

    chatInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleMessageSubmit();
        }
    });

    // Redimensionar textarea automáticamente
    chatInput.addEventListener("input", () => {
        chatInput.style.height = "auto";
        chatInput.style.height = (chatInput.scrollHeight - 4) + "px";
    });

    // Botones de consultas rápidas en caja de bienvenida
    document.querySelectorAll(".quick-query-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const query = btn.getAttribute("data-query");
            chatInput.value = query;
            handleMessageSubmit();
        });
    });

    // Eventos de Proyectos
    if (addProjectBtn) {
        addProjectBtn.addEventListener("click", () => {
            projectNameInput.value = "";
            projectPathInput.value = "";
            projectModalOverlay.classList.remove("hidden");
        });
    }
    
    if (pickFolderBtn) {
        pickFolderBtn.addEventListener("click", async () => {
            pickFolderBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
            pickFolderBtn.disabled = true;
            try {
                const res = await fetch(`http://127.0.0.1:5000/pick_folder`);
                if (res.ok) {
                    const data = await res.json();
                    if (data.path) {
                        projectPathInput.value = data.path;
                        // Extraer el nombre de la carpeta sugerido
                        const folderName = data.path.split(/[/\\]/).pop();
                        if (!projectNameInput.value) {
                            projectNameInput.value = folderName;
                        }
                    }
                }
            } catch (e) {
                console.error("Error abriendo selector:", e);
            }
            pickFolderBtn.innerHTML = '<i class="fa-solid fa-magnifying-glass-folder"></i> Explorar...';
            pickFolderBtn.disabled = false;
        });
    }

    if (projectCancelBtn) {
        projectCancelBtn.addEventListener("click", () => {
            projectModalOverlay.classList.add("hidden");
        });
    }
    if (projectSaveBtn) {
        projectSaveBtn.addEventListener("click", async () => {
            const name = projectNameInput.value.trim();
            const path = projectPathInput.value.trim();
            if (!name || !path) return alert("Llena todos los campos");
            
            projectSaveBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Guardando';
            try {
                const res = await fetch(`${API_URL}/projects`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name, path })
                });
                if (res.ok) {
                    projectModalOverlay.classList.add("hidden");
                    projectNameInput.value = "";
                    projectPathInput.value = "";
                    loadProjects();
                } else {
                    alert("Error creando proyecto");
                }
            } catch(e) {
                alert("Error de red");
            }
            projectSaveBtn.innerHTML = '<i class="fa-solid fa-check"></i> Guardar';
        });
    }
}

// Resetear pantalla para un chat nuevo
function resetChatState() {
    activeSessionId = null;
    sessionTitleDisplay.textContent = "Nueva Conversación";
    messagesList.innerHTML = "";
    welcomeBox.classList.remove("hidden");
    chatInput.value = "";
    chatInput.style.height = "auto";
    searchStatusBox.classList.add("hidden");
    
    // Desmarcar elementos activos en la barra lateral
    document.querySelectorAll(".session-item").forEach(item => {
        item.classList.remove("active");
    });

    // Re-agregar caja de bienvenida
    messagesList.appendChild(welcomeBox);
}

let globalProjectsList = [];
let pendingDeleteAction = null;

const deleteModalOverlay = document.getElementById("delete-modal-overlay");
const deleteModalTitle = document.getElementById("delete-modal-title");
const deleteModalText = document.getElementById("delete-modal-text");
const deleteCancelBtn = document.getElementById("delete-cancel-btn");
const deleteConfirmBtn = document.getElementById("delete-confirm-btn");

function confirmDelete(type, id, name) {
    pendingDeleteAction = { type, id };
    if (type === 'project') {
        if (deleteModalTitle) deleteModalTitle.textContent = "Eliminar Proyecto";
        if (deleteModalText) deleteModalText.textContent = `¿Estás seguro de eliminar el proyecto "${name}"? Se eliminarán también todas las conversaciones asociadas a él.`;
    } else {
        if (deleteModalTitle) deleteModalTitle.textContent = "Eliminar Conversación";
        if (deleteModalText) deleteModalText.textContent = `¿Estás seguro de eliminar la conversación "${name}"?`;
    }
    if (deleteModalOverlay) deleteModalOverlay.classList.remove("hidden");
}

if (deleteCancelBtn) {
    deleteCancelBtn.addEventListener("click", () => {
        if (deleteModalOverlay) deleteModalOverlay.classList.add("hidden");
        pendingDeleteAction = null;
    });
}

if (deleteConfirmBtn) {
    deleteConfirmBtn.addEventListener("click", async () => {
        if (!pendingDeleteAction) return;
        const { type, id } = pendingDeleteAction;
        if (deleteModalOverlay) deleteModalOverlay.classList.add("hidden");
        pendingDeleteAction = null;

        try {
            if (type === 'project') {
                const res = await fetch(`${API_URL}/projects/${id}`, { method: 'DELETE' });
                if (res.ok) {
                    if (activeProjectId === id) {
                        activeProjectId = null;
                        if (activeProjectBadge) activeProjectBadge.classList.add("hidden");
                        resetChatState();
                    }
                    refreshSidebar();
                }
            } else if (type === 'session') {
                const res = await fetch(`${API_URL}/sessions/${id}`, { method: 'DELETE' });
                if (res.ok) {
                    if (activeSessionId === id) {
                        resetChatState();
                    }
                    refreshSidebar();
                }
            }
        } catch (e) {
            console.error("Error al eliminar elemento:", e);
        }
    });
}

// Refrescar toda la barra lateral (Proyectos con chats anidados y Conversaciones generales)
async function refreshSidebar() {
    try {
        const [projRes, sessRes] = await Promise.all([
            fetch(`${API_URL}/projects`),
            fetch(`${API_URL}/sessions`)
        ]);
        
        const projects = await projRes.json();
        const sessions = await sessRes.json();
        globalProjectsList = projects || [];
        
        const projectsList = document.getElementById("projects-list");
        const sessionsList = document.getElementById("sessions-list");
        
        // 1. Renderizar Proyectos con sus chats anidados
        if (projectsList) {
            projectsList.innerHTML = "";
            if (projects && projects.length > 0) {
                projects.forEach(project => {
                    const projectSessions = (sessions || []).filter(s => s.project_id === project.id);
                    const isProjectActive = project.id === activeProjectId;
                    
                    const projItem = document.createElement("li");
                    projItem.className = `project-group-item ${isProjectActive ? 'active-project' : ''}`;
                    projItem.style.marginBottom = "8px";
                    projItem.style.borderRadius = "8px";
                    projItem.style.overflow = "hidden";
                    projItem.style.background = isProjectActive ? "rgba(0, 242, 254, 0.05)" : "transparent";
                    projItem.style.border = isProjectActive ? "1px solid rgba(0, 242, 254, 0.2)" : "1px solid transparent";
                    
                    projItem.innerHTML = `
                        <div class="project-header" style="padding: 8px 12px; display: flex; justify-content: space-between; align-items: center; cursor: pointer; color: ${isProjectActive ? 'var(--accent-cyan)' : 'var(--text-secondary)'}; font-weight: 600; font-size: 0.9rem;">
                            <span class="project-title" style="display: flex; align-items: center; gap: 8px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                                <i class="fa-solid fa-folder${isProjectActive ? '-open' : ''}"></i> ${escapeHTML(project.name)}
                            </span>
                            <div style="display: flex; gap: 4px; align-items: center;">
                                <button class="new-project-chat-btn" title="Nuevo chat en este proyecto" style="background: none; border: none; color: inherit; cursor: pointer; padding: 2px 6px; border-radius: 4px; transition: background 0.2s;">
                                    <i class="fa-solid fa-plus"></i>
                                </button>
                                <button class="delete-project-btn" title="Eliminar proyecto" style="background: none; border: none; color: var(--text-muted); cursor: pointer; padding: 2px 6px; border-radius: 4px; transition: color 0.2s;">
                                    <i class="fa-solid fa-trash"></i>
                                </button>
                            </div>
                        </div>
                        <ul class="project-chats-list" style="list-style: none; padding-left: 15px; margin-top: 4px; display: ${isProjectActive ? 'block' : 'none'};">
                        </ul>
                    `;
                    
                    // Click en (+) para crear chat en este proyecto
                    const addChatBtn = projItem.querySelector(".new-project-chat-btn");
                    addChatBtn.addEventListener("click", (e) => {
                        e.stopPropagation();
                        activeProjectId = project.id;
                        resetChatState();
                        if (activeProjectBadge) activeProjectBadge.classList.remove("hidden");
                        if (activeProjectName) activeProjectName.textContent = project.name;
                        refreshSidebar();
                    });

                    // Click en bote de basura para eliminar proyecto
                    const delProjBtn = projItem.querySelector(".delete-project-btn");
                    delProjBtn.addEventListener("click", (e) => {
                        e.stopPropagation();
                        confirmDelete('project', project.id, project.name);
                    });
                    
                    // Click en cabecera de proyecto para seleccionarlo/desplegarlo
                    const headerDiv = projItem.querySelector(".project-header");
                    headerDiv.addEventListener("click", () => {
                        activeProjectId = project.id;
                        resetChatState();
                        if (activeProjectBadge) activeProjectBadge.classList.remove("hidden");
                        if (activeProjectName) activeProjectName.textContent = project.name;
                        refreshSidebar();
                    });
                    
                    // Anidar chats de este proyecto
                    const chatsListUl = projItem.querySelector(".project-chats-list");
                    if (projectSessions.length > 0) {
                        projectSessions.forEach(session => {
                            const chatLi = document.createElement("li");
                            chatLi.className = `session-item nested-chat ${session.id === activeSessionId ? 'active' : ''}`;
                            chatLi.style.padding = "6px 10px";
                            chatLi.style.fontSize = "0.82rem";
                            chatLi.style.marginBottom = "4px";
                            chatLi.style.display = "flex";
                            chatLi.style.justifyContent = "space-between";
                            chatLi.style.alignItems = "center";

                            chatLi.innerHTML = `
                                <span style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;"><i class="fa-regular fa-message"></i> ${escapeHTML(session.title)}</span>
                                <button class="delete-session-btn" title="Eliminar chat" style="background: none; border: none; color: var(--text-muted); cursor: pointer; padding: 2px 4px; transition: color 0.2s;">
                                    <i class="fa-solid fa-trash"></i>
                                </button>
                            `;
                            chatLi.addEventListener("click", (e) => {
                                e.stopPropagation();
                                selectSession(session);
                            });

                            const delSessBtn = chatLi.querySelector(".delete-session-btn");
                            delSessBtn.addEventListener("click", (e) => {
                                e.stopPropagation();
                                confirmDelete('session', session.id, session.title);
                            });

                            chatsListUl.appendChild(chatLi);
                        });
                    } else {
                        chatsListUl.innerHTML = '<li style="font-size: 0.75rem; color: var(--text-muted); padding: 4px 10px;">Sin chats aún</li>';
                    }
                    
                    projectsList.appendChild(projItem);
                });
            } else {
                projectsList.innerHTML = '<div style="font-size: 12px; color: var(--text-muted); text-align: center; margin-top: 5px;">Sin proyectos</div>';
            }
        }
        
        // 2. Renderizar Conversaciones Sueltas (sin proyecto)
        if (sessionsList) {
            sessionsList.innerHTML = "";
            const standaloneSessions = (sessions || []).filter(s => !s.project_id);
            if (standaloneSessions.length > 0) {
                standaloneSessions.forEach(session => {
                    const li = document.createElement("li");
                    li.className = `session-item ${session.id === activeSessionId ? 'active' : ''}`;
                    li.style.display = "flex";
                    li.style.justifyContent = "space-between";
                    li.style.alignItems = "center";

                    li.innerHTML = `
                        <span style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;"><i class="fa-regular fa-message"></i> ${escapeHTML(session.title)}</span>
                        <button class="delete-session-btn" title="Eliminar chat" style="background: none; border: none; color: var(--text-muted); cursor: pointer; padding: 2px 4px; transition: color 0.2s;">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    `;
                    li.addEventListener("click", () => selectSession(session));

                    const delSessBtn = li.querySelector(".delete-session-btn");
                    delSessBtn.addEventListener("click", (e) => {
                        e.stopPropagation();
                        confirmDelete('session', session.id, session.title);
                    });

                    sessionsList.appendChild(li);
                });
            } else {
                sessionsList.innerHTML = '<div style="font-size: 12px; color: var(--text-muted); text-align: center; margin-top: 10px;">Sin conversaciones generales</div>';
            }
        }
    } catch (e) {
        console.error("Error cargando barra lateral:", e);
    }
}

async function loadSessions() {
    await refreshSidebar();
}

async function loadProjects() {
    await refreshSidebar();
}

// Seleccionar una sesión y cargar su historial
async function selectSession(session) {
    if (isStreaming) return; // Evitar cambiar si está cargando respuesta
    activeSessionId = session.id;
    sessionTitleDisplay.textContent = session.title;
    
    // Actualizar el proyecto activo según la sesión seleccionada
    activeProjectId = session.project_id || null;
    if (activeProjectId) {
        const foundProj = globalProjectsList.find(p => p.id === activeProjectId);
        if (foundProj && activeProjectName) {
            activeProjectName.textContent = foundProj.name;
            if (activeProjectBadge) activeProjectBadge.classList.remove("hidden");
        }
    } else {
        if (activeProjectBadge) activeProjectBadge.classList.add("hidden");
    }
    
    // Marcar activo en CSS en toda la barra lateral
    document.querySelectorAll(".session-item").forEach(item => {
        item.classList.remove("active");
        if (item.getAttribute("data-id") === session.id) {
            item.classList.add("active");
        }
    });

    // Ocultar barra lateral en móvil al hacer clic
    if (window.innerWidth <= 768) {
        sidebar.classList.remove("active");
    }

    welcomeBox.classList.add("hidden");
    messagesList.innerHTML = "";
    
    try {
        const res = await fetch(`${API_URL}/sessions/${session.id}/messages`);
        const messages = await res.json();
        
        messages.forEach(msg => {
            appendMessageToUI(msg.sender, msg.content, msg.sources_used);
        });
        
        scrollToBottom();
    } catch (e) {
        console.error("Error cargando historial de mensajes:", e);
        appendMessageToUI("ami", "[Error]: No se pudo cargar el historial de la conversación.");
    }
}

// Enviar mensaje y orquestar streaming
async function handleMessageSubmit() {
    const text = chatInput.value.trim();
    if (!text || isStreaming) return;

    // Resetear altura de textarea
    chatInput.value = "";
    chatInput.style.height = "auto";
    welcomeBox.classList.add("hidden");

    // Bloquear controles
    isStreaming = true;
    toggleInputState(true);

    let completeResponseText = "";

    try {
        // 1. Si no hay sesión activa, crearla en la base de datos
        if (!activeSessionId) {
            const titleProposal = text.length > 24 ? text.slice(0, 24) + "..." : text;
            const res = await fetch(`${API_URL}/sessions`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title: titleProposal, project_id: activeProjectId })
            });
            const session = await res.json();
            activeSessionId = session.id;
            sessionTitleDisplay.textContent = session.title;
            await loadSessions(); // Recargar barra lateral para ver la sesión activa
        }

        // 2. Renderizar mensaje del usuario en la UI
        appendMessageToUI("user", text);
        scrollToBottom();

        // 3. Preparar mensaje vacío para A.M.I.
        const amiMessageDiv = appendMessageToUI("ami", "");
        const textElement = amiMessageDiv.querySelector(".message-text");
        const bodyElement = amiMessageDiv.querySelector(".message-body");
        scrollToBottom();

        // 4. Iniciar llamada fetch para el Streaming asíncrono
        const requestPayload = { content: text };
        if (typeof pendingImages !== "undefined" && pendingImages.length > 0) {
            requestPayload.images = [...pendingImages];
            pendingImages = [];
            if (typeof renderImagePreviews === "function") renderImagePreviews();
        }

        const response = await fetch(`${API_URL}/sessions/${activeSessionId}/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(requestPayload)
        });

        if (!response.ok) {
            throw new Error(`HTTP Error ${response.status}`);
        }

        // 5. Leer el flujo de datos del body utilizando ReadableStream
        const reader = response.body.getReader();
        const decoder = new TextDecoder("utf-8");
        completeResponseText = "";
        let buffer = "";

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            
            // Procesar líneas delimitadas por \n\n (Server-Sent Events estándar)
            const parts = buffer.split("\n\n");
            buffer = parts.pop(); // Mantener el último segmento incompleto en el buffer

            for (const part of parts) {
                if (!part.trim()) continue;

                // Extraer el evento y la data
                const lines = part.split("\n");
                let eventType = "";
                let eventData = "";

                for (const line of lines) {
                    if (line.startsWith("event: ")) {
                        eventType = line.slice(7).trim();
                    } else if (line.startsWith("data: ")) {
                        eventData = line.slice(6).trim();
                    }
                }

                if (eventData) {
                    let parsedData = null;
                    if (eventData !== "[DONE]") {
                        try {
                            parsedData = JSON.parse(eventData);
                        } catch (err) {
                            console.error("Error parsing JSON data:", err, eventData);
                        }
                    }

                    // Manejar Eventos SSE
                    if (eventType === "status_update" && parsedData) {
                        // Actualizar Loader de estado
                        searchStatusText.textContent = parsedData.text;
                        searchStatusBox.classList.remove("hidden");
                        
                        // Cambiar icono según el tipo de mensaje para interactividad
                        const pulseIcon = searchStatusBox.querySelector(".search-pulse i");
                        if (parsedData.text.includes("Buscando") || parsedData.text.includes("internet") || parsedData.text.includes("fuentes")) {
                            pulseIcon.className = "fa-solid fa-magnifying-glass";
                        } else if (parsedData.text.includes("Ruteando") || parsedData.text.includes("razonamiento") || parsedData.text.includes("modelo")) {
                            pulseIcon.className = "fa-solid fa-route";
                        } else if (parsedData.text.includes("Pensando") || parsedData.text.includes("Analizando") || parsedData.text.includes("complejidad")) {
                            pulseIcon.className = "fa-solid fa-brain";
                        } else if (parsedData.text.includes("memoria") || parsedData.text.includes("local")) {
                            pulseIcon.className = "fa-solid fa-database";
                        } else if (parsedData.text.includes("Vision") || parsedData.text.includes("imágenes")) {
                            pulseIcon.className = "fa-solid fa-eye";
                        } else {
                            pulseIcon.className = "fa-solid fa-spinner fa-spin";
                        }
                        scrollToBottom();
                    } else if (eventType === "search_status" && parsedData) {
                        // Mostrar Loader de búsqueda activa
                        searchStatusText.textContent = `Buscando en la web: "${escapeHTML(parsedData.query)}"...`;
                        searchStatusBox.classList.remove("hidden");
                        const pulseIcon = searchStatusBox.querySelector(".search-pulse i");
                        pulseIcon.className = "fa-solid fa-magnifying-glass";
                        scrollToBottom();
                    } else if (eventType === "sources" && parsedData) {
                        renderSourcesCard(bodyElement, parsedData);
                        scrollToBottom();
                    } else if (eventType === "message" && parsedData) {
                        searchStatusBox.classList.add("hidden");
                        completeResponseText += parsedData.text;
                        textElement.innerHTML = renderMarkdown(completeResponseText);
                        scrollToBottom();
                    } else if (eventType === "files_modified" && parsedData) {
                        renderFilesModifiedCard(bodyElement, parsedData.count, activeSessionId);
                        scrollToBottom();
                    } else if (eventType === "terminal_output" && parsedData) {
                        if (typeof appendTerminalOutput === "function") appendTerminalOutput(parsedData);
                    } else if (eventType === "file_diff" && parsedData) {
                        if (typeof showDiffViewer === "function") showDiffViewer(parsedData.path, parsedData.original, parsedData.new);
                    } else if (eventType === "error" && parsedData) {
                        searchStatusBox.classList.add("hidden");
                        textElement.innerHTML = `<span style="color: var(--level-3);">${escapeHTML(parsedData.detail)}</span>`;
                        scrollToBottom();
                    } else if (eventType === "action_auth" && parsedData) {
                        showHITLModal(parsedData.action_id, parsedData.tool, parsedData.args);
                    }
                }
            }
        }
    } catch (error) {
        console.error("Error en flujo de chat:", error);
        appendMessageToUI("ami", `[Error del sistema]: Ocurrió un error al intentar conectarse con el servidor (${error.message}).`);
    } finally {
        // Desbloquear controles
        isStreaming = false;
        toggleInputState(false);
        searchStatusBox.classList.add("hidden");
        loadSessions(); // Recargar sesiones para actualizar posibles títulos modificados
        chatInput.focus();
        
        // Fase 1.7: Si el modo de voz inmersivo está activo, leer la respuesta en voz alta
        if (window.isVoiceModeActive && window.speakVoiceResponse) {
            window.speakVoiceResponse(completeResponseText);
        }
    }
}

// Bloquear o desbloquear controles de entrada
function toggleInputState(disabled) {
    chatInput.disabled = disabled;
    sendBtn.disabled = disabled;
    if (disabled) {
        sendBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
    } else {
        sendBtn.innerHTML = '<i class="fa-solid fa-paper-plane"></i>';
    }
}

// Insertar un globo de mensaje en la interfaz
function appendMessageToUI(sender, content, sourcesUsed = null) {
    const messageBubble = document.createElement("div");
    messageBubble.className = "message-bubble";
    
    const iconClass = sender === "user" ? "user" : "ami";
    const iconHTML = sender === "user" 
        ? '<i class="fa-solid fa-user"></i>' 
        : '<i class="fa-solid fa-brain"></i>';
    const senderName = sender === "user" ? "Jaime" : "AMI";

    messageBubble.innerHTML = `
        <div class="message-icon ${iconClass}">
            ${iconHTML}
        </div>
        <div class="message-body">
            <span class="message-sender-name">${senderName}</span>
            <div class="message-text">${renderMarkdown(content)}</div>
        </div>
    `;

    messagesList.appendChild(messageBubble);
    
    // Si posee fuentes cargadas desde base de datos, las renderiza inmediatamente
    if (sourcesUsed) {
        const bodyElement = messageBubble.querySelector(".message-body");
        renderSourcesCard(bodyElement, sourcesUsed);
    }

    return messageBubble;
}

// Dibujar la tarjeta de clasificación de fuentes en el cuerpo del mensaje
function renderSourcesCard(messageBody, sourcesData) {
    // Si ya existe una tarjeta de fuentes en este contenedor, la eliminamos
    const existing = messageBody.querySelector(".sources-card");
    if (existing) existing.remove();

    const allowed = sourcesData.allowed || [];
    const blocked = sourcesData.blocked || [];
    
    if (allowed.length === 0 && blocked.length === 0) return;

    const card = document.createElement("div");
    card.className = "sources-card";
    
    card.innerHTML = `
        <span class="sources-card-title">
            <i class="fa-solid fa-shield-halved"></i> Sistema de Filtrado de Verdad (Consulta: "${escapeHTML(sourcesData.search_query || 'Búsqueda')}")
        </span>
        <div class="sources-list-items">
            <!-- Badges cargados dinámicamente -->
        </div>
    `;

    const itemsContainer = card.querySelector(".sources-list-items");

    // Inyectar fuentes permitidas
    allowed.forEach(src => {
        const badge = document.createElement("span");
        badge.className = `source-badge trust-${src.trust_level}`;
        badge.innerHTML = `
            <i class="fa-solid fa-circle-check"></i> ${escapeHTML(src.domain)} (Nivel ${src.trust_level})
        `;
        itemsContainer.appendChild(badge);
    });

    // Inyectar fuentes bloqueadas
    blocked.forEach(src => {
        const badge = document.createElement("span");
        badge.className = "source-badge trust-3";
        badge.title = "Fuente catalogada como Spam o clickbait descartada del prompt de contexto.";
        badge.innerHTML = `
            <i class="fa-solid fa-circle-xmark"></i> ${escapeHTML(src.domain)} (Bloqueado)
        `;
        itemsContainer.appendChild(badge);
    });

    messageBody.appendChild(card);
}

// Dibujar la tarjeta de archivos modificados en el cuerpo del mensaje
function renderFilesModifiedCard(messageBody, count, sessionId) {
    const card = document.createElement("div");
    card.className = "sources-card";
    card.style.background = "rgba(144, 238, 144, 0.05)";
    card.style.border = "1px solid rgba(144, 238, 144, 0.2)";
    
    card.innerHTML = `
        <span class="sources-card-title" style="color: #90ee90;">
            <i class="fa-solid fa-file-code"></i> Acción completada: Se modificaron ${count} archivo(s).
        </span>
        <div style="margin-top: 10px;">
            <button class="btn btn-reject" onclick="undoLastMessage('${sessionId}', this)">
                <i class="fa-solid fa-rotate-left"></i> Deshacer Cambios
            </button>
        </div>
    `;

    messageBody.appendChild(card);
}

window.undoLastMessage = async function(sessionId, btnElement) {
    if (!confirm("¿Seguro que deseas deshacer los cambios en el disco y borrar el último mensaje?")) return;
    btnElement.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Revirtiendo...';
    btnElement.disabled = true;
    try {
        const res = await fetch(`${API_URL}/sessions/${sessionId}/undo`, { method: "POST" });
        if (res.ok) {
            // Recargar la sesión actual
            const title = sessionTitleDisplay.textContent;
            selectSession(sessionId, title);
        } else {
            const data = await res.json();
            alert("Error revirtiendo cambios: " + data.detail);
            btnElement.innerHTML = '<i class="fa-solid fa-rotate-left"></i> Deshacer Cambios';
            btnElement.disabled = false;
        }
    } catch(e) {
        alert("Error de red al intentar deshacer.");
        btnElement.innerHTML = '<i class="fa-solid fa-rotate-left"></i> Deshacer Cambios';
        btnElement.disabled = false;
    }
}

// Desplazar chat hacia abajo
function scrollToBottom() {
    chatArea.scrollTop = chatArea.scrollHeight;
}

// Escapar HTML para evitar inyecciones de código (XSS)
function escapeHTML(str) {
    if (!str) return "";
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Renderizador Markdown Básico en Vanilla JS
function renderMarkdown(text) {
    if (!text) return "";
    
    let html = escapeHTML(text);

    // Parsear el bloque de pensamiento de DeepSeek (<think>...</think>)
    html = html.replace(/&lt;think&gt;([\s\S]*?)&lt;\/think&gt;/g, (match, thinkContent) => {
        return `<div class="thinking-block"><div class="thinking-header"><i class="fa-solid fa-brain"></i> Pensamiento Completado</div><div class="thinking-content">${thinkContent.strip ? thinkContent.strip() : thinkContent.trim()}</div></div>`;
    });

    if (html.includes("&lt;think&gt;")) {
        html = html.replace(/&lt;think&gt;([\s\S]*)/g, (match, thinkContent) => {
            return `<div class="thinking-block"><div class="thinking-header"><i class="fa-solid fa-brain"></i> Analizando...</div><div class="thinking-content">${thinkContent}</div></div>`;
        });
    }

    // 1. Renderizar bloques de código preformateados: ```code```
    html = html.replace(/```([\s\S]*?)```/g, (match, code) => {
        return `<pre><code>${code.trim()}</code></pre>`;
    });

    // 2. Renderizar código en línea: `code`
    html = html.replace(/`([^`\n]+)`/g, '<code>$1</code>');

    // 3. Renderizar negritas: **texto**
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    // 4. Convertir saltos de línea a etiquetas <br> (respetando los bloques <pre>)
    // Primero temporalmente ocultamos los preformateados para no meter saltos de línea repetidos
    const preBlocks = [];
    html = html.replace(/<pre>[\s\S]*?<\/pre>/g, (match) => {
        preBlocks.push(match);
        return `__PRE_BLOCK_PLACEHOLDER_${preBlocks.length - 1}__`;
    });

    // Convertir saltos de línea normales
    html = html.replace(/\n/g, "<br>");

    // Restaurar los pre bloques
    html = html.replace(/__PRE_BLOCK_PLACEHOLDER_(\d+)__/g, (match, index) => {
        return preBlocks[parseInt(index)];
    });

    return html;
}

/* ==========================================================================
   Voice Mode Engine (Fase 1.7 - STT / TTS)
   ========================================================================== */

const voiceBtn = document.getElementById("voice-btn");
const voiceModeOverlay = document.getElementById("voice-mode-overlay");
const closeVoiceBtn = document.getElementById("close-voice-btn");
const voiceOrb = document.getElementById("voice-orb");
const voiceStatusText = document.getElementById("voice-status-text");
const voiceTranscriptPreview = document.getElementById("voice-transcript-preview");

window.isVoiceModeActive = false;
let speechRec = null;
let silenceTimer = null;
let finalTranscript = "";

// Inicializar Web Speech API (STT)
if ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    speechRec = new SpeechRecognition();
    speechRec.continuous = true;
    speechRec.interimResults = true;
    speechRec.lang = 'es-MX'; // Español de México / Genérico

    speechRec.onstart = () => {
        if (!window.isVoiceModeActive) return;
        voiceOrb.classList.add("listening");
        voiceOrb.classList.remove("speaking");
        voiceStatusText.textContent = "Escuchando...";
    };

    speechRec.onresult = (event) => {
        if (!window.isVoiceModeActive) return;
        
        let interimTranscript = '';
        finalTranscript = '';

        for (let i = event.resultIndex; i < event.results.length; ++i) {
            if (event.results[i].isFinal) {
                finalTranscript += event.results[i][0].transcript;
            } else {
                interimTranscript += event.results[i][0].transcript;
            }
        }

        voiceTranscriptPreview.textContent = finalTranscript || interimTranscript;

        // Auto-enviar después de 2 segundos de silencio
        clearTimeout(silenceTimer);
        silenceTimer = setTimeout(() => {
            if (finalTranscript.trim() || interimTranscript.trim()) {
                speechRec.stop();
                chatInput.value = (finalTranscript || interimTranscript).trim();
                voiceStatusText.textContent = "Procesando...";
                voiceOrb.classList.remove("listening");
                voiceTranscriptPreview.textContent = "";
                handleMessageSubmit(); // Enviar silenciosamente al chat principal
            }
        }, 2000);
    };

    speechRec.onerror = (event) => {
        if (event.error !== 'no-speech') {
            voiceStatusText.textContent = "Error de micrófono: " + event.error;
            voiceOrb.classList.remove("listening");
        }
    };

    speechRec.onend = () => {
        // Reiniciar escucha si seguimos en modo voz y no estamos procesando
        if (window.isVoiceModeActive && !isStreaming && !speechSynthesis.speaking) {
            try { speechRec.start(); } catch (e) {}
        }
    };
} else {
    console.warn("Tu entorno actual no soporta Web Speech API nativa.");
    if (voiceBtn) voiceBtn.style.display = "none";
}

// Event Listeners UI Voz
if (voiceBtn) {
    voiceBtn.addEventListener("click", () => {
        window.isVoiceModeActive = true;
        voiceModeOverlay.classList.remove("hidden");
        if (speechRec) {
            try { speechRec.start(); } catch (e) {}
        }
    });
}

if (closeVoiceBtn) {
    closeVoiceBtn.addEventListener("click", () => {
        window.isVoiceModeActive = false;
        voiceModeOverlay.classList.add("hidden");
        if (speechRec) speechRec.stop();
        speechSynthesis.cancel();
        voiceOrb.className = "voice-orb";
        clearTimeout(silenceTimer);
    });
}

let availableVoices = [];

function loadVoices() {
    if ('speechSynthesis' in window) {
        availableVoices = window.speechSynthesis.getVoices();
    }
}

if ('speechSynthesis' in window) {
    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
}

function getFemaleSpanishVoice() {
    if (!availableVoices || availableVoices.length === 0) {
        availableVoices = window.speechSynthesis.getVoices();
    }
    
    // 1. Filtrar todas las voces en español
    const spanishVoices = availableVoices.filter(v => v.lang.toLowerCase().startsWith('es'));
    if (spanishVoices.length === 0) return null;

    // 2. Lista priorizada de nombres femeninos en Windows/Chrome/Edge/Mac
    const femaleNames = ['sabina', 'dalia', 'paloma', 'laura', 'elvira', 'helena', 'hilda', 'victoria', 'monica', 'mónica', 'paola', 'soledad', 'lupe', 'female', 'mujer', 'chica', 'spanish female'];

    for (const name of femaleNames) {
        const match = spanishVoices.find(v => v.name.toLowerCase().includes(name));
        if (match) return match;
    }

    // 3. Excluir voces masculinas explícitamente (Raúl, Pablo, Jorge, Carlos, Male, etc.)
    const maleNames = ['raul', 'raúl', 'pablo', 'jorge', 'carlos', 'juan', 'diego', 'mateo', 'male', 'hombre', 'varon', 'varón'];
    const nonMaleVoice = spanishVoices.find(v => {
        const lowerName = v.name.toLowerCase();
        return !maleNames.some(m => lowerName.includes(m));
    });

    if (nonMaleVoice) return nonMaleVoice;

    // 4. Retornar la primera disponible en español
    return spanishVoices[0];
}

// Reproducción de voz de AMI (TTS)
window.speakVoiceResponse = function(text) {
    if (!window.isVoiceModeActive || !text) return;

    // Asegurarse de cancelar cualquier voz atorada en memoria
    window.speechSynthesis.cancel();

    // Limpiar Emojis y Markdown para que la voz suene natural (sin nombrar emojis)
    let cleanText = text
        .replace(/<[^>]+>/g, '') // Quitar HTML
        .replace(/```[\s\S]*?```/g, ' Aquí tienes el bloque de código solicitado. ') // Omitir lectura literal de código
        .replace(/[*#_`~-]/g, '') // Quitar sintaxis markdown
        .replace(/[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F1E6}-\u{1F1FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}\u{1F900}-\u{1F9FF}\u{1F004}\u{1F0CF}\u{1F170}-\u{1F251}]/gu, '') // Quitar emojis Unicode
        .replace(/\p{Extended_Pictographic}/gu, '') // Quitar pictogramas extendidos
        .replace(/\s+/g, ' ') // Normalizar espacios
        .trim();

    // Dividir en oraciones para una lectura más fluida si es muy largo
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = 'es-MX';
    utterance.rate = 1.05; // Velocidad ligeramente rápida
    utterance.pitch = 1.15; // Tono femenino más amigable y agudo

    // Asignar voz femenina garantizada
    const femaleVoice = getFemaleSpanishVoice();
    if (femaleVoice) {
        utterance.voice = femaleVoice;
    }

    // Actualizar la UI inmediatamente (No esperar al onstart porque a veces la API de Chrome tarda o falla en lanzarlo)
    voiceOrb.classList.add("speaking");
    voiceOrb.classList.remove("listening");
    voiceStatusText.textContent = "AMI está hablando...";

    utterance.onend = () => {
        voiceOrb.classList.remove("speaking");
        voiceStatusText.textContent = "Toca el círculo o empieza a hablar";
        // Reiniciar escucha
        if (window.isVoiceModeActive && speechRec) {
            try { speechRec.start(); } catch (e) {}
        }
    };

    // Timeout de seguridad: Si pasan 10 segundos y sigue hablando gráficamente pero ya acabó, forzar onend
    utterance.onerror = (e) => {
        console.warn("TTS Error: ", e);
        if (utterance.onend) utterance.onend();
    };

    window.speechSynthesis.speak(utterance);
};

// ============================================================================
// SISTEMA HITL (Human-in-the-Loop) - Fase 1.8
// ============================================================================

function showHITLModal(actionId, tool, args) {
    pendingActionId = actionId;
    hitlToolName.textContent = tool;
    
    let commandPreview = "";
    if (tool === "run_command") {
        commandPreview = args.command || "";
    } else if (tool === "read_file" || tool === "write_file" || tool === "list_dir") {
        commandPreview = `Ruta: ${args.path}`;
        if (args.content) {
            commandPreview += `\nContenido a escribir:\n${args.content.substring(0, 300)}...`;
        }
    }
    
    hitlCommandText.textContent = commandPreview;
    hitlOverlay.classList.remove("hidden");
}

function resolveHITLAction(resolution) {
    if (!pendingActionId) return;
    const actionId = pendingActionId;
    pendingActionId = null;
    hitlOverlay.classList.add("hidden");
    
    // Llamar al endpoint del backend para resolver la pausa
    fetch(`${API_URL}/sessions/${activeSessionId}/actions/${actionId}/${resolution}`, {
        method: "POST"
    }).catch(err => console.error("Error resolviendo HITL:", err));
}

hitlApproveBtn.addEventListener("click", () => resolveHITLAction("approve"));
hitlRejectBtn.addEventListener("click", () => resolveHITLAction("reject"));

// ============================================================================
// MÓDULOS AVANZADOS (AMI Vision, Terminal Drawer, Diff Viewer & Buscador)
// ============================================================================

// 1. AMI Vision: Imágenes
let pendingImages = [];
const attachImgBtn = document.getElementById("attach-img-btn");
const imageFileInput = document.getElementById("image-file-input");
const imagePreviewContainer = document.getElementById("image-preview-container");

if (attachImgBtn && imageFileInput) {
    attachImgBtn.addEventListener("click", () => imageFileInput.click());
    imageFileInput.addEventListener("change", (e) => handleFilesSelected(e.target.files));
}

if (chatInput) {
    chatInput.addEventListener("paste", (e) => {
        const items = (e.clipboardData || e.originalEvent.clipboardData).items;
        const files = [];
        for (const item of items) {
            if (item.kind === 'file' && item.type.startsWith('image/')) {
                files.push(item.getAsFile());
            }
        }
        if (files.length > 0) handleFilesSelected(files);
    });

    chatInput.addEventListener("dragover", (e) => e.preventDefault());
    chatInput.addEventListener("drop", (e) => {
        e.preventDefault();
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            const imgFiles = Array.from(e.dataTransfer.files).filter(f => f.type.startsWith("image/"));
            if (imgFiles.length > 0) handleFilesSelected(imgFiles);
        }
    });
}

function handleFilesSelected(files) {
    if (!files) return;
    Array.from(files).forEach(file => {
        if (!file.type.startsWith("image/")) return;
        const reader = new FileReader();
        reader.onload = (e) => {
            pendingImages.push(e.target.result);
            renderImagePreviews();
        };
        reader.readAsDataURL(file);
    });
}

function renderImagePreviews() {
    if (!imagePreviewContainer) return;
    imagePreviewContainer.innerHTML = "";
    if (pendingImages.length === 0) {
        imagePreviewContainer.classList.add("hidden");
        return;
    }
    imagePreviewContainer.classList.remove("hidden");
    pendingImages.forEach((imgSrc, index) => {
        const item = document.createElement("div");
        item.style.position = "relative";
        item.style.display = "inline-block";
        item.innerHTML = `
            <img src="${imgSrc}" style="height: 55px; border-radius: 6px; border: 1px solid var(--accent-cyan); object-fit: cover;">
            <button type="button" style="position: absolute; top: -5px; right: -5px; background: #ef4444; color: white; border: none; border-radius: 50%; width: 18px; height: 18px; font-size: 10px; cursor: pointer; display: flex; align-items: center; justify-content: center;">✕</button>
        `;
        item.querySelector("button").addEventListener("click", () => {
            pendingImages.splice(index, 1);
            renderImagePreviews();
        });
        imagePreviewContainer.appendChild(item);
    });
}

// 2. Terminal Drawer
const terminalDrawer = document.getElementById("terminal-drawer");
const terminalHeader = document.getElementById("terminal-header");
const terminalBody = document.getElementById("terminal-body");
const toggleTerminalBtn = document.getElementById("toggle-terminal-btn");
const clearTerminalBtn = document.getElementById("clear-terminal-btn");
const terminalChevron = document.getElementById("terminal-chevron");

function toggleTerminal(expand) {
    if (!terminalBody) return;
    const isCollapsed = terminalBody.style.display === "none";
    const shouldExpand = expand !== undefined ? expand : isCollapsed;
    
    if (shouldExpand) {
        terminalBody.style.display = "block";
        if (terminalChevron) terminalChevron.className = "fa-solid fa-chevron-down";
    } else {
        terminalBody.style.display = "none";
        if (terminalChevron) terminalChevron.className = "fa-solid fa-chevron-up";
    }
}

if (terminalHeader) terminalHeader.addEventListener("click", () => toggleTerminal());
if (toggleTerminalBtn) toggleTerminalBtn.addEventListener("click", (e) => { e.stopPropagation(); toggleTerminal(); });
if (clearTerminalBtn) clearTerminalBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (terminalBody) terminalBody.innerHTML = '<div style="color: #666; font-style: italic;">[Consola limpia]</div>';
});

function appendTerminalOutput(data) {
    if (!terminalBody) return;
    toggleTerminal(true);
    
    const block = document.createElement("div");
    block.style.marginBottom = "8px";
    block.style.borderBottom = "1px solid rgba(255,255,255,0.05)";
    block.style.paddingBottom = "5px";
    
    const cmdLine = document.createElement("div");
    cmdLine.style.color = "#00f2fe";
    cmdLine.style.fontWeight = "bold";
    cmdLine.innerHTML = `<i class="fa-solid fa-angle-right"></i> PowerShell: ${escapeHTML(data.command || '')}`;
    block.appendChild(cmdLine);
    
    if (data.stdout) {
        const outDiv = document.createElement("div");
        outDiv.style.color = "#90ee90";
        outDiv.textContent = data.stdout;
        block.appendChild(outDiv);
    }
    
    if (data.stderr) {
        const errDiv = document.createElement("div");
        errDiv.style.color = "#ff6b6b";
        errDiv.textContent = data.stderr;
        block.appendChild(errDiv);
    }
    
    terminalBody.appendChild(block);
    terminalBody.scrollTop = terminalBody.scrollHeight;
}

// 3. Diff Viewer Modal
const diffModalOverlay = document.getElementById("diff-modal-overlay");
const diffFilePath = document.getElementById("diff-file-path");
const diffContentBox = document.getElementById("diff-content-box");
const closeDiffBtn = document.getElementById("close-diff-btn");

if (closeDiffBtn && diffModalOverlay) {
    closeDiffBtn.addEventListener("click", () => diffModalOverlay.classList.add("hidden"));
}

function showDiffViewer(filePath, original, newContent) {
    if (!diffModalOverlay || !diffContentBox) return;
    diffFilePath.textContent = `Archivo: ${filePath}`;
    
    const origLines = (original || "").split("\n");
    const newLines = (newContent || "").split("\n");
    
    let html = "";
    const maxLen = Math.max(origLines.length, newLines.length);
    
    for (let i = 0; i < maxLen; i++) {
        const oldL = origLines[i];
        const newL = newLines[i];
        
        if (oldL !== undefined && newL !== undefined) {
            if (oldL === newL) {
                html += `<div style="color: #8b949e;">  ${escapeHTML(oldL)}</div>`;
            } else {
                html += `<div style="background: rgba(255, 0, 0, 0.15); color: #ff7b72;">- ${escapeHTML(oldL)}</div>`;
                html += `<div style="background: rgba(0, 255, 0, 0.15); color: #7ee787;">+ ${escapeHTML(newL)}</div>`;
            }
        } else if (oldL !== undefined) {
            html += `<div style="background: rgba(255, 0, 0, 0.15); color: #ff7b72;">- ${escapeHTML(oldL)}</div>`;
        } else if (newL !== undefined) {
            html += `<div style="background: rgba(0, 255, 0, 0.15); color: #7ee787;">+ ${escapeHTML(newL)}</div>`;
        }
    }
    
    diffContentBox.innerHTML = html || '<div style="color: #888;">Sin cambios detectados.</div>';
    diffModalOverlay.classList.remove("hidden");
}

// 4. Buscador en Tiempo Real en Barra Lateral
const sidebarSearch = document.getElementById("sidebar-search");
if (sidebarSearch) {
    sidebarSearch.addEventListener("input", (e) => {
        const query = e.target.value.toLowerCase().trim();
        const sessionItems = document.querySelectorAll(".session-item");
        const projectItems = document.querySelectorAll(".project-group-item");
        
        if (!query) {
            sessionItems.forEach(el => el.style.display = "");
            projectItems.forEach(el => el.style.display = "");
            return;
        }
        
        sessionItems.forEach(el => {
            const text = el.textContent.toLowerCase();
            if (text.includes(query)) {
                el.style.display = "";
            } else {
                el.style.display = "none";
            }
        });

        projectItems.forEach(el => {
            const text = el.textContent.toLowerCase();
            if (text.includes(query)) {
                el.style.display = "";
                const ul = el.querySelector(".project-chats-list");
                if (ul) ul.style.display = "block";
            } else {
                const hasMatchingChild = Array.from(el.querySelectorAll(".nested-chat")).some(c => c.style.display !== "none");
                if (hasMatchingChild) {
                    el.style.display = "";
                } else {
                    el.style.display = "none";
                }
            }
        });
    });
}
hitlRejectBtn.addEventListener("click", () => resolveHITLAction("reject"));
