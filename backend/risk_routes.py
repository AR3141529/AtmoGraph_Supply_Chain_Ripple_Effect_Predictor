
import json
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/risk", tags=["Risk Analysis"])

RESULTS_DIR = (
    Path(__file__).resolve().parent.parent
    / "Risk_analysis"
    / "results"
)


def read_csv_file(filename):
    path = RESULTS_DIR / filename

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Result file not found: {filename}"
        )

    try:
        return pd.read_csv(path)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read {filename}: {str(exc)}"
        )


def records_without_nan(df):
    clean_df = df.astype(object).where(pd.notna(df), None)
    return clean_df.to_dict(orient="records")


@router.get("/companies")
def get_company_risks(
    search: str = "",
    tier: str = "",
    limit: int = Query(default=100, ge=1, le=500)
):
    df = read_csv_file("company_risk_scores.csv")

    if search:
        df = df[
            df["company"].str.contains(
                search, case=False, na=False
            )
        ]

    if tier:
        df = df[
            df["risk_tier"].str.lower() == tier.lower()
        ]

    return {
        "total": len(df),
        "data": records_without_nan(df.head(limit))
    }


@router.get("/top-companies")
def get_top_risky_companies():
    df = read_csv_file("top25_risky_companies.csv")

    return {
        "total": len(df),
        "data": records_without_nan(df)
    }


@router.get("/summary")
def get_risk_summary():
    path = RESULTS_DIR / "risk_analysis_summary.json"

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Risk summary file not found"
        )

    try:
        with open(path, "r") as file:
            return json.load(file)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read risk summary: {str(exc)}"
        )


@router.get("/model-evaluation")
def get_model_evaluation():
    df = read_csv_file("model_evaluation_risk.csv")

    return {
        "total": len(df),
        "data": records_without_nan(df)
    }


@router.get("/scenarios")
def get_scenarios(
    disruption_type: str = "",
    tier: str = "",
    limit: int = Query(default=100, ge=1, le=500)
):
    df = read_csv_file("scenario_risk_scores.csv")

    if disruption_type:
        df = df[
            df["disruption_type_std"].str.contains(
                disruption_type, case=False, na=False
            )
        ]

    if tier:
        df = df[
            df["scenario_tier"].str.lower() == tier.lower()
        ]

    return {
        "total": len(df),
        "data": records_without_nan(df.head(limit))
    }
