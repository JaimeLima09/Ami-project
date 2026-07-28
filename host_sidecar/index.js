const express = require('express');
const cors = require('cors');
const { exec } = require('child_process');
const fs = require('fs');
const path = require('path');

const app = express();
app.use(cors());
app.use(express.json());

app.post('/execute', (req, res) => {
    const { command } = req.body;
    if (!command) {
        return res.status(400).json({ error: "Falta el comando." });
    }
    
    console.log(`[EXECUTE] Executing command: ${command}`);

    exec(command, { shell: 'powershell.exe' }, (error, stdout, stderr) => {
        console.log(`[EXECUTE] result - error: ${error ? error.code : 0}, stdout: ${stdout}, stderr: ${stderr}`);
        res.json({
            stdout: stdout || "",
            stderr: stderr || "",
            return_code: error ? error.code : 0
        });
    });
});

app.post('/read_file', (req, res) => {
    const { path: filePath } = req.body;
    if (!filePath) return res.status(400).json({ error: "Falta la ruta." });

    if (!fs.existsSync(filePath)) {
        return res.json({ error: "El archivo no existe." });
    }

    try {
        const content = fs.readFileSync(filePath, 'utf8');
        res.json({ content });
    } catch (e) {
        res.status(500).json({ error: e.message });
    }
});

app.post('/write_file', (req, res) => {
    const { path: filePath, content } = req.body;
    if (!filePath) return res.status(400).json({ error: "Falta la ruta." });

    try {
        const dir = path.dirname(filePath);
        if (!fs.existsSync(dir)) {
            fs.mkdirSync(dir, { recursive: true });
        }
        fs.writeFileSync(filePath, content || "", 'utf8');
        res.json({ success: true });
    } catch (e) {
        res.status(500).json({ error: e.message });
    }
});

app.post('/list_dir', (req, res) => {
    const { path: dirPath } = req.body;
    if (!dirPath) return res.status(400).json({ error: "Falta la ruta." });

    if (!fs.existsSync(dirPath)) {
        return res.json({ error: "El directorio no existe." });
    }

    try {
        const items = fs.readdirSync(dirPath, { withFileTypes: true });
        const result = items.map(item => ({
            name: item.name,
            is_dir: item.isDirectory()
        }));
        res.json({ contents: result });
    } catch (e) {
        res.status(500).json({ error: e.message });
    }
});

app.post('/delete_file', (req, res) => {
    const { path: filePath } = req.body;
    if (!filePath) return res.status(400).json({ error: "Falta la ruta." });

    if (fs.existsSync(filePath)) {
        try {
            fs.unlinkSync(filePath);
            res.json({ success: true });
        } catch (e) {
            res.status(500).json({ error: e.message });
        }
    } else {
        res.json({ success: true, note: "El archivo no existía." });
    }
});

app.get('/pick_folder', (req, res) => {
    const psCommand = `powershell.exe -STA -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; $form = New-Object System.Windows.Forms.Form; $form.TopMost = $true; $folderBrowser = New-Object System.Windows.Forms.FolderBrowserDialog; $folderBrowser.Description = 'Seleccionar Carpeta'; $result = $folderBrowser.ShowDialog($form); if ($result -eq 'OK') { Write-Output $folderBrowser.SelectedPath }"`;
    
    exec(psCommand, (error, stdout, stderr) => {
        if (error) {
            return res.status(500).json({ error: error.message });
        }
        res.json({ path: stdout.trim() });
    });
});

const PORT = 5000;
app.listen(PORT, () => {
    console.log(`[AMI Host Sidecar] Escuchando en http://127.0.0.1:${PORT}`);
});
