import os
import json
import psycopg2
from openai import OpenAI
from dotenv import load_dotenv
from psycopg2.extras import execute_batch  

import io
from typing import List, Dict, Tuple, Any, Union, Optional

# Load environment variables
load_dotenv()
openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
db_url: str = os.getenv("DATABASE_URL", "")

# Validate environment variables
if not openai_api_key:
    raise ValueError("OPENAI_API_KEY is not set in environment variables.")
if not db_url:
    raise ValueError("DATABASE_URL is not set in environment variables.")

# Initialize clients
client: OpenAI = OpenAI(api_key=openai_api_key)
conn: psycopg2.extensions.connection = psycopg2.connect(db_url)
cur: psycopg2.extensions.cursor = conn.cursor()

def create_embedding_batch(records: List[Dict[str, Any]]) -> str:
    """Create and process embedding batch without temp files"""
    input_lines: List[str] = []
    for record in records:
        text: str = f"ID: {record['id']}, PRODUCT NAME: {record['product_name']}, TYPE: {record['product_type']}, DESCRIPTION: {record['long_description']}"
        input_lines.append(json.dumps({
            "custom_id": f"{record['id']}",
            "method": "POST",
            "url": "/v1/embeddings",
            "body": {
                "model": "text-embedding-3-small",
                "input": text,
                "encoding_format": "float",
                "dimensions": 1536
            }
        }))
    
    # Create in-memory file
    file_bytes = io.BytesIO("\n".join(input_lines).encode('utf-8'))
    
    # Upload to OpenAI
    uploaded_file = client.files.create(
        file=("batch_input.jsonl", file_bytes),
        purpose="batch"
    )
    
    # Create batch job
    batch = client.batches.create(
        input_file_id=uploaded_file.id,
        endpoint="/v1/embeddings",
        completion_window="24h"
    )
    print(f"Created batch: {batch.id}")
    return batch.id

def monitor_batch(batch_id: str) -> str:
    try:
        batch = client.batches.retrieve(batch_id)
        
        if batch.status == "completed":
            if not batch.output_file_id:
                raise ValueError("Batch completed but missing output_file_id")
            return batch.output_file_id
        if batch.status in ["failed", "expired", "cancelled"]:
            raise Exception(f"Batch {batch.status}")
        
    except Exception as e:
        print(f"Monitoring error: {str(e)}")
        raise e


def process_results(output_file_id: str) -> List[Tuple[int, str]]:
    """Retrieve and parse batch results"""
    try:
        content: str = client.files.content(output_file_id).text

        results: List[Dict] = [json.loads(line) for line in content.splitlines() if line]
        
        updates: List[Tuple[int, str]] = []
        errors: List[Dict] = []
        
        for result in results:
            try:
                if result.get("response", {}).get("status_code") == 200:
                    product_id: int = int(result["custom_id"].split("_")[1])
                    embedding: List[float] = result["response"]["body"]["data"][0]["embedding"]
                    updates.append((product_id, json.dumps(embedding)))
                else:
                    errors.append({
                        "custom_id": result.get("custom_id", "unknown"),
                        "status": result.get("response", {}).get("status_code", "unknown"),
                        "error": result.get("response", {}).get("body", {}).get("error", {})
                    })
            except (KeyError, ValueError, IndexError) as e:
                errors.append({
                    "custom_id": result.get("custom_id", "unknown"),
                    "error": f"Parsing error: {str(e)}"
                })
        
        if errors:
            print(f"Encountered {len(errors)} errors in batch results")
            with open("batch_errors.json", "w") as err_file:
                json.dump(errors, err_file, indent=2)
            
        return updates
    except Exception as e:
        print(f"Error processing results: {str(e)}")
        raise e

def update_database(updates: List[Tuple[int, str]]) -> None:
    """Bulk update database"""
    if not updates:
        print("No updates to process")
        return
        
    try:

        updates_reordered = [(embedding, id) for id, embedding in updates]

        update_query = """
            UPDATE financial_products
            SET embedding = %s::vector
            WHERE id = %s
        """
        execute_batch(
            cur,
            update_query,
            updates_reordered,
            page_size=100
        )
        conn.commit()
        print(f"Updated {len(updates)} embeddings")
    except Exception as e:
        conn.rollback()
        print(f"Database update failed: {str(e)}")
        raise

def main() -> None:
    try:
        print("Starting embedding update process...")
        
        # Fetch records needing embeddings
        cur.execute("""
            SELECT id, product_name, product_type, bank, long_description
            FROM financial_products
            WHERE embedding IS NULL
        """)
        
        records: List[Dict[str, Any]] = []
        for row in cur.fetchall():
            records.append({
                "id": row[0],
                "product_name": row[1],
                "product_type": row[2],
                "bank": row[3],
                "long_description": row[4]
            })
        
        if not records:
            print("No records need updating")
            return
        
        total_records: int = len(records)
        print(f"Found {total_records} records needing embeddings")
        
        # Process in chunks of 50,000
            
            
        batch_id: str = create_embedding_batch(records)
        output_file_id: str = monitor_batch(batch_id)
        print(f"Created batch {batch_id} and monitor it with {output_file_id}")
            
        print("All embeddings updated successfully!")
        
    except Exception as e:
        print(f"Critical error: {str(e)}")
        if conn:
            conn.rollback()
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()
        print("Database connection closed")

