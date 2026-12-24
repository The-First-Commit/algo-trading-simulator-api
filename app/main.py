from fastapi import FastAPI

app = FastAPI(title="Algorithmic Trading Simulator API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
