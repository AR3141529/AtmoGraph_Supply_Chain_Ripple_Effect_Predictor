
import csv
from connect import driver

query = """
MATCH (source:Company {company_id: "nvda"})

CALL {
    WITH source
    MATCH path = (source)-[:SUPPLIES_TO*1..5]->(affected:Company)
    WITH affected, min(length(path)) AS level
    RETURN
        "DOWNSTREAM" AS direction,
        affected.name AS company_name,
        affected.company_id AS company_id,
        level AS ripple_level

    UNION ALL

    WITH source
    MATCH path = (supplier:Company)-[:SUPPLIES_TO*1..5]->(source)
    WITH supplier, min(length(path)) AS level
    RETURN
        "UPSTREAM" AS direction,
        supplier.name AS company_name,
        supplier.company_id AS company_id,
        level AS ripple_level
}

RETURN direction, company_name, company_id, ripple_level
ORDER BY direction, ripple_level, company_name
"""

try:
    with driver.session(database="neo4j") as session:
        results = session.run(query)
        records = [dict(record) for record in results]

    with open("data/nvidia_combined_impact_report.csv", "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "direction",
                "company_name",
                "company_id",
                "ripple_level"
            ]
        )
        writer.writeheader()
        writer.writerows(records)

    downstream = sum(1 for r in records if r["direction"] == "DOWNSTREAM")
    upstream = sum(1 for r in records if r["direction"] == "UPSTREAM")

    print("Combined impact report created successfully!")
    print("Downstream companies:", downstream)
    print("Upstream suppliers:", upstream)
    print("Total records:", len(records))
    print("File: data/nvidia_combined_impact_report.csv")

finally:
    driver.close()
