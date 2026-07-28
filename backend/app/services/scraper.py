import httpx
from bs4 import BeautifulSoup
import logging
import re

logger = logging.getLogger("ami.scraper")

# Headers simulados para evitar ser bloqueados por bots de seguridad básicos
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.8,en-US;q=0.5,en;q=0.3"
}

async def scrape_url(url: str, max_chars: int = 6000, timeout_seconds: int = 7) -> str:
    """
    Descarga el contenido de una URL y extrae el texto limpio y estructurado de forma asíncrona.
    """
    try:
        async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True, verify=False) as client:
            response = await client.get(url, timeout=timeout_seconds)
            
            if response.status_code != 200:
                logger.warning(f"Error HTTP {response.status_code} al acceder a {url}")
                return ""
                
            content_type = response.headers.get("content-type", "").lower()
            if "text/html" not in content_type:
                logger.warning(f"Tipo de contenido no soportado ({content_type}) en {url}")
                return ""

            html_content = response.text
            return clean_html(html_content, max_chars)
    except httpx.TimeoutException:
        logger.warning(f"Timeout al intentar acceder a {url}")
        return ""
    except Exception as e:
        logger.error(f"Error raspando la URL {url}: {str(e)}")
        return ""

def clean_html(html_content: str, max_chars: int) -> str:
    """
    Parsea el contenido HTML con BeautifulSoup, remueve elementos ruidosos y limpia el texto.
    """
    soup = BeautifulSoup(html_content, "html.parser")

    # Remover elementos que no contienen contenido textual útil
    for element in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "iframe", "svg", "form", "button"]):
        element.decompose()

    # Extraer texto de elementos semánticos principales
    content_blocks = []
    
    # Buscamos en el main/article primero para darles prioridad
    main_or_article = soup.find(["main", "article"])
    target_root = main_or_article if main_or_article else soup

    for elem in target_root.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "pre", "code"]):
        text = elem.get_text(separator=" ", strip=True)
        if text:
            # Si es un encabezado, le damos formato Markdown simple para estructura
            if elem.name.startswith("h"):
                level = int(elem.name[1])
                content_blocks.append(f"\n{'#' * level} {text}\n")
            elif elem.name in ["pre", "code"]:
                content_blocks.append(f"\n```\n{text}\n```\n")
            else:
                content_blocks.append(text)

    # Unir todos los bloques con espacios o saltos de línea
    raw_text = "\n".join(content_blocks)
    
    # Limpiar espacios en blanco consecutivos y saltos de línea redundantes
    cleaned_text = re.sub(r'\n\s*\n', '\n\n', raw_text)
    cleaned_text = re.sub(r'[ \t]+', ' ', cleaned_text).strip()

    # Truncar al límite establecido
    if len(cleaned_text) > max_chars:
        return cleaned_text[:max_chars] + "\n... [Contenido truncado por longitud] ..."
        
    return cleaned_text
