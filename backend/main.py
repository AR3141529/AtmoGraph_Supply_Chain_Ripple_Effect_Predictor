from risk_routes import router as risk_router
from graph_routes import router as graph_router
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
import pandas as pd
from pathlib import Path
# API endpoints for retrieving supply chain information
app = FastAPI(
    title="AtmoGraph API",
    description="Supply Chain Ripple Effect Predictor",
    version="1.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(risk_router)
app.include_router(graph_router)
DATASET_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "cleaned"
    / "sectivia-relations (1).csv"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to AtmoGraph",
        "status": "Backend is running successfully"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/companies")
def get_companies():
    if not DATASET_PATH.exists():
        return {"error": "Dataset not found"}

    df = pd.read_csv(DATASET_PATH)

    return {
        "total_records": len(df),
        "columns": df.columns.tolist(),
        "data": df.head(10).fillna("").to_dict(orient="records")
    }


@app.get("/suppliers")
def get_suppliers():
    df = pd.read_csv(DATASET_PATH)

    suppliers = df[
        ["supplier_id", "supplier_name", "supplier_ticker"]
    ].drop_duplicates()

    suppliers = suppliers.fillna("")

    return {
        "total_suppliers": len(suppliers),
        "data": suppliers.to_dict(orient="records")
    }


@app.get("/customers")
def get_customers():
    df = pd.read_csv(DATASET_PATH)

    customers = df[
        ["customer_id", "customer_name", "customer_ticker"]
    ].drop_duplicates()

    customers = customers.fillna("")

    return {
        "total_customers": len(customers),
        "data": customers.to_dict(orient="records")
    }


@app.get("/relationships")
def get_relationships():
    df = pd.read_csv(DATASET_PATH)

    relationships = df[
        [
            "supplier_id",
            "supplier_name",
            "customer_id",
            "customer_name",
            "sector",
            "supplier_sector",
            "customer_sector"
        ]
    ].drop_duplicates()

    relationships = relationships.fillna("")

    return {
        "total_relationships": len(relationships),
        "data": relationships.head(50).to_dict(orient="records")
    }


@app.get("/disruptions")
def get_disruptions():
    disruptions = [
        {
            "id": 1,
            "event": "Factory Shutdown",
            "location": "India",
            "sector": "Manufacturing",
            "severity": "High",
            "status": "Demo"
        },
        {
            "id": 2,
            "event": "Transportation Delay",
            "location": "China",
            "sector": "Logistics",
            "severity": "Medium",
            "status": "Demo"
        },
        {
            "id": 3,
            "event": "Raw Material Shortage",
            "location": "USA",
            "sector": "Automotive",
            "severity": "High",
            "status": "Demo"
        },
        {
            "id": 4,
            "event": "Port Congestion",
            "location": "Singapore",
            "sector": "Logistics",
            "severity": "Medium",
            "status": "Demo"
        }
    ]

    return {
        "total_disruptions": len(disruptions),
        "data": disruptions
    }


@app.get("/risk-predictions")
def get_risk_predictions():
    predictions = [
        {
            "company": "Company A",
            "risk_score": 85,
            "risk_level": "High",
            "estimated_delay_days": 7,
            "status": "Demo"
        },
        {
            "company": "Company B",
            "risk_score": 60,
            "risk_level": "Medium",
            "estimated_delay_days": 4,
            "status": "Demo"
        },
        {
            "company": "Company C",
            "risk_score": 25,
            "risk_level": "Low",
            "estimated_delay_days": 1,
            "status": "Demo"
        }
    ]

    return {
        "total_predictions": len(predictions),
        "data": predictions
    }
