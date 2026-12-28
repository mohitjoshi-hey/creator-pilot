from fastapi import FastAPI

app = FastAPI(
    title="Creator Pilot API",
    description="AI-native creator campaign planning system",
    version="0.1.0",
)


@app.get("/")
def home():
    return {"message": "Creator Pilot API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}
