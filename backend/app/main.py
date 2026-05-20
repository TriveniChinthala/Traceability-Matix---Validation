from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.upload import clear_runtime_storage_on_startup, router as upload_router
from app.routes.mapping import router as mapping_router
from app.routes.matrix import router as matrix_router
from app.routes.rag import router as rag_router


@asynccontextmanager
async def lifespan(app):
    clear_runtime_storage_on_startup()
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router)
app.include_router(mapping_router)
app.include_router(matrix_router)
app.include_router(rag_router)


@app.get("/")
def home():
    return {"message": "Traceability Matrix API Running"}
