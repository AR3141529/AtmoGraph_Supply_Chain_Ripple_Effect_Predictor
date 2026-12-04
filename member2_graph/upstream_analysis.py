
from connect import driver


def analyze_upstream(company_id, max_depth=5):

    query = """
    MATCH path = (supplier:Company)
                 -[:SUPPLIES_TO*1..5]->
                 (target:Company {company_id: $company_id})

    WHERE length(path) <= $max_depth

    WITH supplier, min(length(path)) AS ripple_level

    RETURN DISTINCT
        supplier.name AS supplier_name,
        supplier.company_id AS supplier_id,
        ripple_level

    ORDER BY ripple_level
    """

    with driver.session(database="neo4j") as session:
        results = session.run(
            query,
            company_id=company_id,
            max_depth=max_depth
        )

        print("\nUPSTREAM SUPPLY CHAIN ANALYSIS")
        print("==============================")

        total = 0

        for record in results:
            print("Supplier:", record["supplier_name"])
            print("Supplier ID:", record["supplier_id"])
            print("Upstream Level:", record["ripple_level"])
            print("------------------------------")
            total += 1

        print("Total upstream suppliers:", total)


if __name__ == "__main__":
    try:
        analyze_upstream("nvda", 5)
    finally:
        driver.close()
