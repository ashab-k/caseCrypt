"""
CaseCrypt Backend — FastAPI entrypoint
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import close_db, connect_db
from routers import auth, blockchain, case_qa, cases, contradictions, extract, rag, similarity, upload
from services.blockchain_service import init_ledger


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    init_ledger()
    yield
    await close_db()


app = FastAPI(
    title="CaseCrypt API",
    description="Smart Legal Case Intelligence System — AI/NLP + Blockchain Evidence Integrity",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Phase 1 routers
app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(cases.router, prefix="/api/cases", tags=["Cases"])
app.include_router(upload.router, prefix="/api/cases", tags=["Upload"])
# Phase 3 public statute research
app.include_router(rag.router, prefix="/api", tags=["Research"])
# Phase 2 routers
app.include_router(extract.router, prefix="/api/cases", tags=["Extract"])
# Phase 4 — contradictions, similarity, case Q&A
app.include_router(contradictions.router, prefix="/api/cases", tags=["Contradictions"])
app.include_router(similarity.router, prefix="/api/cases", tags=["Similarity"])
app.include_router(case_qa.router, prefix="/api/cases", tags=["Case Q&A"])
# Phase 5 — append-only custody ledger
app.include_router(blockchain.router, prefix="/api", tags=["Evidence Integrity"])


@app.get("/api/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "CaseCrypt API", "version": "1.0.0"}
