import httpx
from bs4 import BeautifulSoup
from fastapi.concurrency import run_in_threadpool
from typing import List, Dict
import logging

logger = logging.getLogger("ami.search")

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.8,en-US;q=0.5,en;q=0.3"
}

def _sync_custom_search(query: str, max_results: int) -> List[Dict[str, str]]:
    logger.info(f"Iniciando búsqueda DDG custom para query: '{query}'")
    try:
        url = "https://html.duckduckgo.com/html/"
        params = {"q": query}
        
        # Realizamos la petición POST simulando el formulario de búsqueda
        with httpx.Client(headers=DEFAULT_HEADERS, follow_redirects=True) as client:
            response = client.post(url, data=params, timeout=10.0)
            
            if response.status_code != 200:
                logger.error(f"Error en respuesta de DDG: Status Code {response.status_code}")
                return []
                
            soup = BeautifulSoup(response.text, "html.parser")
            results = []
            result_divs = soup.find_all("div", class_="result")
            
            for div in result_divs:
                title_a = div.find("a", class_="result__a")
                snippet_p = div.find("a", class_="result__snippet")
                if title_a:
                    title = title_a.get_text(strip=True)
                    href = title_a.get("href", "")
                    snippet = snippet_p.get_text(strip=True) if snippet_p else ""
                    
                    # Descartar anuncios / redirecciones patrocinadas
                    if "y.js" in href or href.startswith("/y.js") or "ad_provider" in href:
                        continue
                        
                    results.append({
                        "title": title,
                        "url": href,
                        "snippet": snippet
                    })
                    
                    if len(results) >= max_results:
                        break
                        
            logger.info(f"Búsqueda DDG custom retornó {len(results)} resultados orgánicos.")
            return results
    except Exception as e:
        logger.exception(f"Error en custom search para '{query}': {str(e)}")
        return []

async def search_web(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """
    Realiza una búsqueda asíncrona directa sobre la versión HTML de DuckDuckGo.
    """
    return await run_in_threadpool(_sync_custom_search, query, max_results)
