from fastapi import FastAPI

app = FastAPI(
    title="AI Customer Support",
    description="A simple AI-powered customer support system.",
)

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}