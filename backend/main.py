"""Local HTTP adapter; the scientific engine also runs in GitHub Pages."""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import engine
from engine import Data, Plot, Plan, Import, Records, compute, plot, plan, load, compare

app = FastAPI(title="Map Accuracy Toolkit API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])

@app.exception_handler(engine.HTTPException)
async def engine_error(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

@app.post("/api/compute")
def calculate(d: Data):
    return compute(d)

@app.post("/api/import")
def import_data(d: Import):
    return load(d)

@app.post("/api/plan")
def sample_plan(d: Plan):
    return plan(d)

@app.post("/api/compare")
def comparison(d: Records):
    return compare(d)

@app.post("/api/plot")
def render_plot(d: Plot):
    result = plot(d)
    return Response(result.body, media_type=result.media_type, headers=result.headers)
