from fastapi import FastAPI

app = FastAPI(
    title="Spend It Right API",
    description="AI-native creator campaign planning system",
    version="0.1.0",
)


@app.get("/")
def home():
    return {"message": "Spend It Right API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}
