import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from neo4j import GraphDatabase

# Load the existing Member 2 environment settings
env_path = Path(__file__).resolve().parent.parent / "member2_graph" / ".env"
load_dotenv(env_path)

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")

router = APIRouter(prefix="/graph", tags=["Graph Analysis"])

driver = None

if URI and USERNAME and PASSWORD:
    driver = GraphDatabase.driver(
        URI,
        auth=(USERNAME, PASSWORD)
    )


@router.get("/ripple/{company_id}")
def get_ripple_effect(company_id: str):
    if driver is None:
        raise HTTPException(
            status_code=500,
            detail="Neo4j connection settings are missing."
        )

    try:
        with driver.session(database="neo4j") as session:

            source_result = session.run(
                """
                MATCH (c:Company {company_id: $company_id})
                RETURN c.company_id AS company_id, c.name AS name
                """,
                company_id=company_id
            ).single()

            if source_result is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Company '{company_id}' not found."
                )

            source = dict(source_result)

            result = session.run(
                """
                MATCH (source:Company {company_id: $company_id})
                      -[:SUPPLIES_TO*1..5]->(affected:Company)
                WITH affected, min(length(
                    shortestPath(
                        (source)-[:SUPPLIES_TO*1..5]->(affected)
                    )
                )) AS ripple_level
                RETURN
                    affected.company_id AS company_id,
                    affected.name AS company_name,
                    affected.ticker AS ticker,
                    affected.sector AS sector,
                    ripple_level
                ORDER BY ripple_level, company_name
                """,
                company_id=company_id
            )
            companies = [record.data() for record in result]

            level_summary = {
                str(level): sum(
                    1 for company in companies
                    if company["ripple_level"] == level
                )
                for level in range(1, 6)
            }

            return {
                "source": source,
                "total_affected": len(companies),
                "level_summary": level_summary,
                "affected_companies": companies
            }

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Graph analysis failed: {str(error)}"
        )
