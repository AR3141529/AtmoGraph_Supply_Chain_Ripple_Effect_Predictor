
import csv
from connect import driver

query = """
MATCH path = (supplier:Company)
             -[:SUPPLIES_TO*1..5]->
             (target:Company {company_id: "nvda"})

WITH supplier, min(length(path)) AS upstream_level

RETURN
    supplier.name AS supplier_name,
    supplier.company_id AS supplier_id,
    upstream_level

ORDER BY upstream_level
"""

try:
    with driver.session(database="neo4j") as session:
        results = session.run(query)
        records = [dict(record) for record in results]

    with open("data/nvidia_upstream_report.csv", "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "supplier_name",
                "supplier_id",
                "upstream_level"
            ]
        )

        writer.writeheader()
        writer.writerows(records)

    print("Upstream CSV report created successfully!")
    print("Total upstream suppliers:", len(records))
    print("File: data/nvidia_upstream_report.csv")

finally:
    driver.close()
