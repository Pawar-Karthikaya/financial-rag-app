import os
from dotenv import load_dotenv

dotenv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(dotenv_path)

from fastapi import FastAPI, UploadFile, File, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
import os
from .models import UploadResponse, AskRequest, AskResponse, HealthResponse
from .rag import process_upload, ask_question, llm, embeddings

app = FastAPI(title="Document Q&A API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_methods=["*"],
    allow_headers=["*"],
)

uploaded_files = {}

@app.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    filename = file.filename.lower()
    if not (filename.endswith(".txt") or filename.endswith(".pdf")):
        raise HTTPException(status_code=415, detail="Only .txt and .pdf files are allowed")
    
    # Read content
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File is empty")
    
    # Process
    try:
        doc_id, total_chunks = process_upload(content, file.filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")
        
    uploaded_files[doc_id] = file.filename
    
    return UploadResponse(
        document_id=doc_id,
        filename=file.filename,
        total_chunks=total_chunks
    )

@app.post("/ask", response_model=AskResponse)
async def ask_question_endpoint(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    try:
        answer, sources = ask_question(request.document_id, request.question)
    except ValueError:
        raise HTTPException(status_code=404, detail="Document not found")
    except Exception as e:
        # LLM call fails
        raise HTTPException(status_code=503, detail=f"LLM service unavailable: {str(e)}")
    
    return AskResponse(answer=answer, sources=sources)

@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        llm_model=llm.model_name,
        embedding_model="sentence-transformers/all-MiniLM-L6-v2"
    )