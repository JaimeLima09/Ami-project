-- Crear extensión para UUID y vectores si no existen
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- Tabla de almacenamiento de conocimiento semántico (Memoria RAG)
CREATE TABLE IF NOT EXISTS knowledge_store (
    id SERIAL PRIMARY KEY,
    url TEXT NOT NULL,
    domain VARCHAR(255) NOT NULL,
    chunk_content TEXT NOT NULL,
    embedding vector(768) NOT NULL, -- nomic-embed-text genera vectores de 768-dim
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Índice HNSW para acelerar búsquedas de similitud coseno
CREATE INDEX IF NOT EXISTS knowledge_embedding_idx 
ON knowledge_store USING hnsw (embedding vector_cosine_ops);


-- Tabla de Clasificación de Fuentes
CREATE TABLE IF NOT EXISTS source_classification (
    id SERIAL PRIMARY KEY,
    domain VARCHAR(255) UNIQUE NOT NULL,
    trust_level INT NOT NULL CHECK (trust_level IN (1, 2, 3)),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de Sesiones de Conversación
CREATE TABLE IF NOT EXISTS sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de Historial de Mensajes
CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    session_id UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    sender VARCHAR(50) NOT NULL CHECK (sender IN ('user', 'ami')),
    content TEXT NOT NULL,
    sources_used JSONB, -- Metadatos sobre fuentes aprobadas / bloqueadas en este paso
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Semilla de clasificación de fuentes (Seeds iniciales)
INSERT INTO source_classification (domain, trust_level, description) VALUES
    -- Nivel 1: Alta Confianza (Documentación oficial, académica)
    ('arxiv.org', 1, 'Repositorio de artículos científicos y preprints académicos'),
    ('docs.python.org', 1, 'Documentación oficial del lenguaje de programación Python'),
    ('wikipedia.org', 1, 'Enciclopedia libre colaborativa y multilingüe'),
    ('github.com', 1, 'Plataforma de desarrollo colaborativo y código fuente'),
    ('ietf.org', 1, 'Documentación oficial de estándares de Internet (RFCs)'),
    ('w3.org', 1, 'Estándares web de la World Wide Web Consortium'),
    ('mozilla.org', 1, 'Documentación de MDN Web Docs y recursos web'),
    ('peps.python.org', 1, 'Python Enhancement Proposals (PEPs) oficiales'),
    
    -- Nivel 2: Neutral (Blogs, foros y comunidades de discusión)
    ('stackoverflow.com', 2, 'Foro de preguntas y respuestas para programadores profesionales'),
    ('reddit.com', 2, 'Red de comunidades y discusión social'),
    ('medium.com', 2, 'Plataforma de publicación de blogs de tecnología y opinión'),
    ('dev.to', 2, 'Comunidad de desarrolladores con artículos y tutoriales'),
    ('github.io', 2, 'Páginas personales y documentación de proyectos alojadas en GitHub'),
    ('news.ycombinator.com', 2, 'Hacker News - Discusión de tecnología y startups'),
    ('hashnode.dev', 2, 'Blogs técnicos de desarrolladores en Hashnode'),

    -- Nivel 3: Spam / No confiable
    ('spam-domain.com', 3, 'Ejemplo de dominio clasificado como Spam de prueba'),
    ('clickbait-news.net', 3, 'Ejemplo de dominio de noticias falsas y clickbait');
