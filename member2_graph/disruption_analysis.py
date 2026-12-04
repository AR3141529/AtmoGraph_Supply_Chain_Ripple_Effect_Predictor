from connect import driver


def analyze_disruption(disruption_id):

    query = """
    MATCH (d:Disruption {disruption_id: $disruption_id})
          -[:AFFECTS]->
          (source:Company)

    MATCH path = (source)-[:SUPPLIES_TO*1..5]->(affected:Company)

    WITH d, source, affected, min(length(path)) AS ripple_level

    RETURN
        d.disruption_id AS disruption_id,
        d.type AS disruption_type,
        d.severity AS severity,
        source.name AS source_company,
        affected.name AS affected_company,
        affected.company_id AS company_id,
        ripple_level

    ORDER BY ripple_level
    """

    with driver.session(database="neo4j") as session:
        results = session.run(
            query,
            disruption_id=disruption_id
        )

        print("\nDISRUPTION IMPACT ANALYSIS")
        print("==========================")

        for record in results:
            print("Disruption ID:", record["disruption_id"])
            print("Disruption Type:", record["disruption_type"])
            print("Severity:", record["severity"])
            print("Source Company:", record["source_company"])
            print("Affected Company:", record["affected_company"])
            print("Company ID:", record["company_id"])
            print("Ripple Level:", record["ripple_level"])
            print("--------------------------")


if __name__ == "__main__":
    try:
        analyze_disruption("D_NVDA_001")
    finally:
        driver.close()