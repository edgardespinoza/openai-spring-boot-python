from generate_embedded_batch import conn, monitor_batch, process_results, update_database
from typing import List, Dict, Tuple, Any, Union, Optional

def main() -> None:
    try:
        
        batch_id: str = "batch_68a2151082ec8190a41d1a9ebbbb7a12"  
        output_file_id: str = monitor_batch(batch_id)
        print(f"file batch {batch_id} and monitor it with {output_file_id}")

        if output_file_id: 
            updates: List[Tuple[int, str]] = process_results(output_file_id)

            update_database(updates)
            
            print("All embeddings updated successfully!")
        
    except Exception as e:
        print(f"Critical error: {str(e)}")
        if conn:
            conn.rollback()
    finally:
  
        if conn:
            conn.close()
        print("Database connection closed")

if __name__ == "__main__":
    main()