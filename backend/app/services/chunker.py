from typing import List

def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> List[str]:
    """
    Divide un texto largo en fragmentos más pequeños (chunks) respetando 
    los límites de párrafos o frases en la medida de lo posible.
    """
    if not text:
        return []
        
    # Limpieza inicial de saltos de línea excesivos
    text = text.strip()
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
            
        # Caso A: El párrafo entra en el chunk actual
        if len(current_chunk) + len(para) < chunk_size:
            current_chunk += para + "\n\n"
        else:
            # Guardamos el chunk actual si existe
            if current_chunk:
                chunks.append(current_chunk.strip())
            
            # Caso B: El párrafo individual supera el tamaño de chunk permitido
            # Lo dividimos por frases para no truncarlo de forma tosca
            if len(para) > chunk_size:
                sentences = para.split(". ")
                sub_chunk = ""
                for sent in sentences:
                    sent = sent.strip()
                    if not sent:
                        continue
                    # Asegurar restaurar el punto final al dividir
                    if not sent.endswith("."):
                        sent += "."
                        
                    if len(sub_chunk) + len(sent) < chunk_size:
                        sub_chunk += sent + " "
                    else:
                        if sub_chunk:
                            chunks.append(sub_chunk.strip())
                        sub_chunk = sent + " "
                if sub_chunk:
                    current_chunk = sub_chunk
                else:
                    current_chunk = ""
            else:
                current_chunk = para + "\n\n"
            
    # Guardar residuo final
    if current_chunk:
        chunks.append(current_chunk.strip())
        
    return chunks
