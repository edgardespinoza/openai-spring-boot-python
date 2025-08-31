import os
import psycopg2
from psycopg2.extras import DictCursor
from openai import OpenAI
from typing import List, Dict, Any
from dotenv import load_dotenv

load_dotenv()
openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
db_url: str = os.getenv("DATABASE_URL", "")

client = OpenAI(api_key=openai_api_key)

def get_embedding(text: str, model: str = "text-embedding-3-small") -> List[float]:
    text = text.replace("\n", " ")
    response = client.embeddings.create(input=[text], model=model)
    return response.data[0].embedding

def semantic_search(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    
    db_url = os.getenv("DATABASE_URL", "")
    if not db_url:
        raise ValueError("DATABASE_URL is not set in environment variables.")
    
    query_embedding = get_embedding(query)
    
    results = []
    conn = None
    try:
        conn = psycopg2.connect(db_url)
        with conn.cursor(cursor_factory=DictCursor) as cur:
            search_query = """
                SELECT 
                    id,
                    product_name,
                    product_type,
                    bank,
                    long_description,
                    1 - (embedding <=> %s::vector) AS similarity
                FROM financial_products
                ORDER BY embedding <=> %s::vector
                LIMIT %s
            """
            cur.execute(search_query, (query_embedding, query_embedding, top_k))
            
            for row in cur.fetchall():
                results.append(dict(row))
                
    except Exception as e:
        print(f"Error en búsqueda semántica: {str(e)}")
        raise
    finally:
        if conn:
            conn.close()
    
    return results

if __name__ == "__main__":
    q = "tarjeta de crédito sin cuota de mantenimiento y con recompensas en supermercados"
    results = semantic_search(q, top_k=5)
    for r in results:
        print(f"{r['id']} — {r['product_name']} ({r['bank']}) — similarity: {r['similarity']:.4f}")
        print(r["long_description"][:200], "...\n")