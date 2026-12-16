# AgentInsure Stage 2 RAG Architecture

## Architecture

```mermaid
flowchart LR
    PDF[Insurance PDF] --> Parser[PyMuPDF extraction]
    Parser --> Cleaner[Text cleaning]
    Cleaner --> Chunker[Clause-aware chunking]
    Chunker --> Embeddings[MiniLM embeddings]
    Embeddings --> FAISS[FAISS IndexFlatIP]
    Chunker --> PostgreSQL[PostgreSQL chunk metadata]
    FAISS --> Retrieval[Filtered semantic retrieval]
    PostgreSQL --> Retrieval
    Retrieval --> Prompt[Grounded prompt and citations]
    Prompt --> LLM[Optional OpenAI-compatible LLM]
```

## Components

- `pdf_parser.py` extracts text per page and rejects unreadable or scanned-only PDFs.
- `text_cleaner.py` normalizes whitespace and removes repeated header/footer candidates.
- `chunker.py` detects numbered clauses and preserves headings, clause numbers, and page numbers.
- `embeddings.py` loads `all-MiniLM-L6-v2` once and normalizes batches of vectors.
- `vector_store.py` persists `IndexFlatIP` in `data/faiss/` using inner product ranking.
- `document_service.py` and SQLAlchemy models maintain PDF, policy, and chunk metadata.
- `retrieval_service.py` maps FAISS IDs back to PostgreSQL chunks and applies filters.
- `rag_service.py` sends only retrieved evidence to an optional OpenAI-compatible provider.

## API endpoints

- `POST /api/v1/documents/upload`: multipart PDF upload and ingestion.
- `GET /api/v1/documents`: filter documents by insurer, type, or processing status.
- `GET /api/v1/documents/{document_id}`: document metadata and chunk count.
- `POST /api/v1/retrieval/search`: semantic retrieval.
- `POST /api/v1/questions/ask`: grounded answer with citations or an unavailable-LLM fallback.

Upload example:

```powershell
curl.exe -F "file=@sample_policy.pdf" -F "insurer=Acme" -F "product_name=Family Health" -F "insurance_type=health" http://localhost:8000/api/v1/documents/upload
```

Search example:

```json
{"query":"What is the maternity waiting period?","insurer":null,"insurance_type":"health","top_k":5}
```

## Persistence

Raw PDFs are stored under `data/raw/policies` and the FAISS index under `data/faiss`. Docker mounts persistent named volumes for both locations. PostgreSQL remains the source of truth for chunk IDs and policy metadata.

## Duplicate and failure handling

The ingestion service rejects the same filename for the same insurer and product. Database transactions roll back on ingestion failures. FAISS writes happen before database commit, and search results only include vectors that resolve to existing PostgreSQL chunks.

## Grounding and citations

Citations are produced only from retrieved chunk metadata and contain policy ID, filename, clause number, page number, chunk ID, and retrieved text. When the LLM is not configured or reachable, retrieval still works and the response clearly reports unavailable answer generation.

Set `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL`, or configure `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL`.

## Evaluation

`eval/golden_questions.json` contains 20 clearly synthetic fixture questions covering health and term-life topics. `eval/evaluate_retrieval.py` calculates Hit@k, Recall@k, average retrieval latency, retrieval success rate, and no-result count. Actual policy accuracy requires real uploaded policy documents and documented expected clause IDs.

## Testing

```powershell
pytest
docker compose config --quiet
npm test
npm run build
```

Use Swagger at `http://localhost:8000/docs` to upload PDFs and exercise all Stage 2 endpoints.
