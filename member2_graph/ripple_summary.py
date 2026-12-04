from connect import driver

query = """
MATCH (d:Disruption {disruption_id: "D_NVDA_001"})
      -[:AFFECTS]->
      (source:Company)

MATCH path = (source)-[:SUPPLIES_TO*1..5]->(affected:Company)

WITH affected, min(length(path)) AS ripple_level

RETURN
    ripple_level,
    count(affected) AS affected_companies

ORDER BY ripple_level
"""

try:
    with driver.session(database="neo4j") as session:
        results = session.run(query)

        print("\nRIPPLE EFFECT SUMMARY")
        print("=====================")

        total = 0

        for record in results:
            level = record["ripple_level"]
            count = record["affected_companies"]

            total += count

            print(f"Level {level}: {count} companies")

        print("---------------------")
        print("Total affected companies:", total)

finally:
    driver.close()
    