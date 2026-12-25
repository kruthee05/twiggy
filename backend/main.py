import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Add parent directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import settings
from backend.database import engine, Base
from backend.seed_database import seed_db

# Create DB tables
Base.metadata.create_all(bind=engine)

from backend.api import auth, profile, eval as eval_api, restaurants, cart, orders, safety, chat, meal
from backend.mcp import server as mcp_server

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        seed_db()
    except Exception as e:
        print(f"Startup seed notice: {e}")
    async with mcp_server.mcp.session_manager.run():
        yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Twiggy Genie+ - Safety-first, constraint-aware, multilingual AI food concierge API & Remote MCP Server.",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(eval_api.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(safety.router)
app.include_router(chat.router)
app.include_router(meal.router)
app.mount("/mcp", mcp_server.mcp_app)

@app.get("/")
def root():
    return {
        "status": "online",
        "app": settings.PROJECT_NAME,
        "mcp_endpoint": "/mcp",
        "eval_token_endpoint": "/api/eval/token",
        "docs": "/docs"
    }

@app.get("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
