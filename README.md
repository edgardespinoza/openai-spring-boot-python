# 🏦 AI Banking Assistant with Spring Boot, PostgreSQL, OpenAI & RAG

This project implements an **AI-powered banking assistant** for **Ecuador Demo Bank**, enhanced with **Retrieval-Augmented Generation (RAG)**.  
The assistant is capable of:

- Answering customer queries about financial products using **semantic search** over a vector database (pgvector + PostgreSQL).  
- Providing **accurate, up-to-date product information** retrieved from the `financial_products` table.  
- Maintaining **chat memory** for multi-turn conversations.  
- Scheduling appointments to pick up products in **Quito, Pichincha, or Guayaquil**.  

By combining **Spring Boot**, **Spring AI**, and **RAG techniques**, the system ensures that responses are not only fluent but also **grounded in real banking product data**.

---

## 🚀 Features

- **Spring Boot** application with AI integration
- **Chat memory** stored in PostgreSQL using `JdbcChatMemoryRepository`
- **Vector search with PgVector** for semantic similarity
- **Custom tools** (e.g., product scheduling)
- **REST API** endpoint for customer interaction
- **Docker Compose** for database setup
- **Embedded generation scripts** in Python for semantic search

---

## 📂 Project Structure

```
assistant/
 ├── src/main/java/com/eexpinor/assistant/
 │    ├── AssistantApplication.java       # Main Spring Boot application
 │        ├── AssistantController         # REST API for AI Assistant
 │        ├── ProductScheduler            # Custom scheduling tool
 │        ├── FinancialProductVectorStore # Vector search implementation
 │
 ├── src/main/resources/
 │    ├── application.properties      # Spring configuration
 │
 ├── generate-embedded/
 │    ├── generate_embedded_batch.py  # Batch embedding generator
 │    ├── semantic_search.py          # Semantic search tester
 │    ├── update_embedded_database.py # Update embeddings in DB
 │
 ├── docker-compose.yaml              # PostgreSQL + pgvector setup
 ├── init.sql                         # SQL schema for financial products
 ├── build.gradle                     # Gradle dependencies
 └── README.md                        # Documentation
```

---

## ⚙️ Setup

### 1. Clone repository

```bash
git clone https://github.com/your-repo/assistant.git
cd assistant
```

### 2. Configure environment variables

Create a `.env` file inside `generate-embedded/` with:

```env
OPENAI_API_KEY=your_openai_api_key
DATABASE_URL=jdbc:postgresql://localhost:5432/partners_db
DATABASE_USERNAME=postgres
DATABASE_PASSWORD=postgres
```

### 3. Start PostgreSQL with pgvector

```bash
docker-compose up -d
```

This creates a database `partners_db` with table:

```sql
CREATE TABLE financial_products (
  id SERIAL PRIMARY KEY,
  product_name VARCHAR,
  product_type VARCHAR,
  bank VARCHAR,
  long_description TEXT,
  embedding VECTOR(1536)
);
```

### 4. Run embedding generation

Inside `generate-embedded/`:

```bash
python generate_embedded_batch.py
python update-embedded-database.py
```

### 5. Run Spring Boot application

```bash
./gradlew bootRun
```

---

## 📡 API Usage

### Endpoint

```http
GET /{user}/assistant?question=...
```

Example:

```http
GET http://localhost:8080/john/assistant?question=¿Qué tarjetas de crédito ofrecen en Quito?
```

### Response

```json
{
  "answer": "Ofrecemos la Tarjeta  Club Platinum con beneficios exclusivos en Quito."
}
```

---

## 🧩 Tech Stack

- **Java 21**, **Spring Boot 3**
- **Spring AI** (chat, memory, embeddings, vector search)
- **PostgreSQL + pgvector**
- **Docker Compose**
- **Python 3** for embedding generation

---

## 👨‍💻 Author

Developed by **eexpinor** 🚀  
For internal use in **Ecuador Demo Bank**.

---

---

## 🧪 Example Queries

You can interact with the assistant using `httpie` or `curl`.

```bash
# Ask for a product with miles
http :8080/user/assistant question=="tarjeta de crédito sin cuota de mantenimiento y con recompensas en supermercados"
http :8080/user/assistant question=="quiero una tarjeta con millas"

# Schedule a product pickup in Quito
http :8080/user/assistant question=="programe una cita de la opcion 2 en Quito, usted vea la disponibilidad"
```
