from fastapi import FastAPI

app = FastAPI(title="HBntory Backoffice")


@app.get("/health")
def health():
    return {"status": "ok"}