from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .app.routes import router
import uvicorn
import os

app = FastAPI()

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust this as needed for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the API routes with a global prefix
app.include_router(router, prefix="/api")

if __name__ == "__main__":
    # Load environment variables from .env file
    from dotenv import load_dotenv
    load_dotenv()

    # Get the host and port from environment variables or use defaults
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))

    # Start the application
    uvicorn.run(app, host=host, port=port)