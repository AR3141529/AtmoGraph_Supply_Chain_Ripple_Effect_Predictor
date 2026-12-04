
from connect import driver


def analyze_ripple(company_id, max_depth=5):

    query = """
    MATCH path = (source:Company {company_id: $company_id})
                 -[:SUPPLIES_TO*1..5]->
                 (affected:Company)

    WHERE length(path) <= $max_depth

    RETURN DISTINCT
        affected.name AS affected_company,
        affected.company_id AS company_id,
        min(length(path)) AS ripple_level

    ORDER BY ripple_level
    """

    with driver.session(database="neo4j") as session:
        results = session.run(
            query,
            company_id=company_id,
            max_depth=max_depth
        )

        print("\nSUPPLY CHAIN RIPPLE EFFECT ANALYSIS")
        print("-----------------------------------")

        for record in results:
            print("Affected Company:", record["affected_company"])
            print("Company ID:", record["company_id"])
            print("Ripple Level:", record["ripple_level"])
            print("-----------------------------------")


if __name__ == "__main__":
    try:
        analyze_ripple("nvda", 5)
    finally:
        driver.close()
