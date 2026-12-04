import csv
from connect import driver

query = """
MATCH path = (source:Company {company_id: "nvda"})
              -[:SUPPLIES_TO*1..5]->
              (affected:Company)

WITH affected, min(length(path)) AS ripple_level

RETURN
    affected.name AS affected_company,
    affected.company_id AS company_id,
    ripple_level

ORDER BY ripple_level
"""

try:
    with driver.session(database="neo4j") as session:
        results = session.run(query)
        records = [dict(record) for record in results]

    with open("data/nvidia_ripple_report.csv", "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "affected_company",
                "company_id",
                "ripple_level"
            ]
        )
        writer.writeheader()
        writer.writerows(records)

    print("CSV report created successfully!")
    print("Total affected companies:", len(records))
    print("File: data/nvidia_ripple_report.csv")

finally:
    driver.close()