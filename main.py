import os
import uuid
import shutil
from typing import List

from fastapi import (FastAPI, UploadFile, File, Form, Request, Header,HTTPException)
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from auth import pwd_context
from passlib.context import CryptContext
from fastapi import HTTPException
from fastapi.responses import RedirectResponse
import pdfplumber
from sentence_transformers import SentenceTransformer
import chromadb
from dotenv import load_dotenv
import os
import google.generativeai as genai
load_dotenv()

genai.configure(
    api_key=os.getenv("GEMINI_API_KEY")
)

model = genai.GenerativeModel("gemini-2.5-pro")
from auth import (
    hash_password,
    verify_password,
    create_token,
    verify_token
)
from fastapi.responses import RedirectResponse
print("API key:",os.getenv("GEMINI_API_KEY"))
for m in genai.list_models():
    print(m.name)


app = FastAPI(title="PDF Chatbot")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize components
embedder = SentenceTransformer('all-MiniLM-L6-v2')
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection("pdf_docs")



users={}
def get_current_user(
    authorization: str = Header(None)
):

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Login required"
        )

    token = authorization.replace(
        "Bearer ",
        ""
    )

    username = verify_token(token)

    if not username:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    return username

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def extract_text_from_pdf(file_path: str) -> List[dict]:
    pages = []
    with pdfplumber.open(file_path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append({"page": i, "text": text})
    return pages

@app.post("/signup")
async def signup(
    username: str = Form(...),
    password: str = Form(...)
):

    if len(password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=400,
            detail="Password cannot be longer than 72 characters."
        )

    hashed_password = pwd_context.hash(password)
    users[username]=hashed_password

    return {"message": "User created successfully"}



@app.post("/login")
async def login(
    username: str = Form(...),
    password: str = Form(...)
):

    # Check username exists
    if username not in users:
        raise HTTPException(
            status_code=401,
            detail="Invalid username"
        )

    # Verify password
    if not verify_password(
        password,
        users[username]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid password"
        )

    # Create JWT token
    token = create_token(username)

    # Redirect to home page
    response = RedirectResponse(
        url="/",
        status_code=303
    )

    # Store token in cookie
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True
    )

    return response

@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse(
        "login.html",
        {"request": request}
    )

@app.get("/signup")
async def signup_page(request: Request):
    return templates.TemplateResponse(
        "signup.html",
        {"request": request}
    )

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/upload")
async def upload_pdfs(
    files: List[UploadFile] = File(...),
    authorization: str = Header(None)
):
    '''username = get_current_user(
    authorization
)'''
    doc_ids = []
    for file in files:
        if not file.filename.lower().endswith(".pdf"):
            continue
            
        file_id = str(uuid.uuid4())
        file_path = f"{UPLOAD_DIR}/{file_id}.pdf"
        
        with open(file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        
        # Extract text
        pages = extract_text_from_pdf(file_path)
        
        # Chunk and embed
        for page in pages:
            chunk_size = 1000
            overlap = 200
            text = page["text"]
            chunks = []
            for i in range(0, len(text), chunk_size - overlap):
                chunk = text[i:i + chunk_size]
                if chunk.strip():
                    chunks.append(chunk)
            
            if chunks:
                embeddings = embedder.encode(chunks).tolist()
                
                collection.add(
                    documents=chunks,
                    embeddings=embeddings,
                    metadatas=[{
                        "page": page["page"], 
                        "doc_id": file_id, 
                        "filename": file.filename
                    } for _ in chunks],
                    ids=[f"{file_id}_p{page['page']}_{i}" for i in range(len(chunks))]
                )
        
        doc_ids.append(file_id)
    
    return {"message": f"Successfully processed {len(doc_ids)} PDF(s)", "doc_ids": doc_ids}

@app.post("/chat")
async def chat(
    question: str = Form(...),
    authorization: str = Header(None)
):
    ''' username = get_current_user(
    authorization
)'''
    
    if not question.strip():
        return {"answer": "Please ask a question.", "sources": [], "excerpts": []}
    
    # Retrieve relevant chunks
    query_embedding = embedder.encode(question).tolist()
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=8,
        include=["documents", "metadatas"]
    )
    
    if not results['documents'][0]:
        return {
            "answer": "I couldn't find any relevant information in the uploaded documents.",
            "sources": [],
            "excerpts": []
        }
    
    context = "\n\n---\n\n".join(results['documents'][0])
    sources = results['metadatas'][0]
    
    # Enhanced prompt
    prompt = f"""Answer the question using ONLY the provided context from the PDFs.
Be precise, concise, and cite page numbers when possible.
If the answer is not in the context, say "I don't have enough information."

Context:
{context}

Question: {question}

Answer:"""

    try:
        response =model.generate_content(prompt)

        answer = response.text
    except Exception as e:
        answer = f"Error generating response: {str(e)}"
    
    # Unique sources
    source_info = list(set([f"Page {s['page']} ({s['filename']})" for s in sources]))
    
    return {
        "answer": answer,
        "sources": source_info[:5],  # limit sources
        "excerpts": results['documents'][0][:3]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
