import os
import hashlib
import tempfile
from dotenv import load_dotenv

dotenv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(dotenv_path)

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_classic.chains import RetrievalQA
from langchain_core.prompts import PromptTemplate


vectorstores = {}
chunks_map = {}

embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

llm = ChatGroq(
    api_key=os.getenv("GROQ_API_KEY"),
    model="llama-3.3-70b-versatile",
    temperature=0.0   # lower = more factual
)

PROMPT_TEMPLATE = """You are a strict assistant. Answer only using the provided context.
If the answer is not in the context, say exactly: "I don't know – the document does not contain that information."

Context:
{context}

Question: {question}

Answer:"""

prompt = PromptTemplate(template=PROMPT_TEMPLATE, input_variables=["context", "question"])

def process_upload(file_bytes: bytes, filename: str):
    """Split text/pdf, embed, store in FAISS, return doc_id and chunk count."""
    
    if filename.lower().endswith(".pdf"):
        # Save bytes to a temporary PDF file for PyPDFLoader
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
            temp_file.write(file_bytes)
            temp_path = temp_file.name
        
        try:
            from langchain_community.document_loaders import PyPDFLoader
            loader = PyPDFLoader(temp_path)
            docs = loader.load()
            
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=150,
                separators=["\n\n", "\n", " ", ""]
            )
            split_docs = splitter.split_documents(docs)
            
            for i, doc in enumerate(split_docs):
                doc.metadata["chunk_index"] = i
                
            vectorstore = FAISS.from_documents(split_docs, embeddings)
            
            # Generate a unique document ID
            doc_id = hashlib.md5(f"{filename}{file_bytes[:100]}".encode(errors="ignore")).hexdigest()[:8]
            
            vectorstores[doc_id] = vectorstore
            chunks_map[doc_id] = [doc.page_content for doc in split_docs]
            
            return doc_id, len(split_docs)
            
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
    else:
        # Process text file
        file_content = file_bytes.decode("utf-8", errors="ignore")
        
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=150,
            separators=["\n\n", "\n", " ", ""]
        )
        chunks = splitter.split_text(file_content)
        
        docs = []
        for i, chunk in enumerate(chunks):
            doc = Document(page_content=chunk, metadata={"chunk_index": i})
            docs.append(doc)
        
        vectorstore = FAISS.from_documents(docs, embeddings)
        
        doc_id = hashlib.md5(f"{filename}{file_content[:100]}".encode()).hexdigest()[:8]
        
        vectorstores[doc_id] = vectorstore
        chunks_map[doc_id] = chunks
        
        return doc_id, len(chunks)

def ask_question(doc_id: str, question: str):
    """Retrieve relevant chunks and generate answer with source indices."""
    if doc_id not in vectorstores:
        raise ValueError("Document not found")
    
    vectorstore = vectorstores[doc_id]
    
    retriever = vectorstore.as_retriever(search_kwargs={"k": 5})
    
    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        retriever=retriever,
        chain_type_kwargs={"prompt": prompt},
        return_source_documents=True
    )
    
    result = qa_chain.invoke({"query": question})
    answer = result["result"]
    source_docs = result["source_documents"]
    
    source_indices = [doc.metadata["chunk_index"] for doc in source_docs]
    
    return answer, source_indices