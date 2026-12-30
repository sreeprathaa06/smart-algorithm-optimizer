
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Rain Prediction API",
    description="API for predicting rainfall and supporting irrigation decisions.",
    version="1.0.0"
)

# Allow frontend communication during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def home():
    return {
        "success": True,
        "message": "Rain Prediction Backend is running!"
    }


@app.get("/health")
def health_check():
    return {
        "success": True,
        "status": "healthy"
    }
