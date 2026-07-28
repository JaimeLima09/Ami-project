from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import subprocess
import os

app = FastAPI(title="A.M.I. Host Sidecar")

# Permitir conexiones desde cualquier origen (Docker backend / Tauri frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CommandRequest(BaseModel):
    command: str

class ReadFileRequest(BaseModel):
    path: str

class WriteFileRequest(BaseModel):
    path: str
    content: str

@app.post("/execute")
def execute_command(req: CommandRequest):
    try:
        # Ejecutamos en powershell
        result = subprocess.run(
            ["powershell", "-Command", req.command],
            capture_output=True,
            text=True,
            shell=True
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "return_code": result.returncode
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/read_file")
def read_file(req: ReadFileRequest):
    try:
        if not os.path.exists(req.path):
            return {"error": "El archivo no existe."}
        with open(req.path, "r", encoding="utf-8") as f:
            content = f.read()
        return {"content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/write_file")
def write_file(req: WriteFileRequest):
    try:
        # Asegurar que la ruta sea válida incluso si no tiene directorio
        dir_name = os.path.dirname(req.path)
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
            
        with open(req.path, "w", encoding="utf-8") as f:
            f.write(req.content)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
