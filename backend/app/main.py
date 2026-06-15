from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import data, forecast, analytics, decisions, dashboard

app = FastAPI(
    title="Demand Forecasting API",
    description="Backend for demand forecasting and analytics dashboard",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(data.router,      prefix="/api/data",      tags=["Data Management"])
app.include_router(forecast.router,  prefix="/api/forecast",  tags=["Forecasting"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(decisions.router, prefix="/api/decisions", tags=["Decision Support"])


@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/")
def root():
    return {"message": "API is running 🚀"}