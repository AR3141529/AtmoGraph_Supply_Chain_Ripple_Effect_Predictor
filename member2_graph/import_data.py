
import pandas as pd
from connect import driver

# Read the cleaned datasets
nodes = pd.read_csv("data/nodes_clean.csv")
edges = pd.read_csv("data/edges_clean.csv")


def import_companies(tx, companies):
    query = """
    UNWIND $companies AS row
    MERGE (c:Company {company_id: toString(row.node_id)})
    SET c.name = row.name,
    c.ticker = row.ticker,
    c.sector = row.sector,
    c.segment = row.segment,
    c.role = row.role,
    c.n_customers = row.n_customers,
    c.n_suppliers = row.n_suppliers,
    c.downstream_reach = row.downstream_reach,
    c.upstream_reach = row.upstream_reach,
    c.betweenness = row.betweenness,
    c.sim_expected_cascade = row.sim_expected_cascade
    """
    tx.run(query, companies=companies)


def import_relationships(tx, relationships):
    query = """
    UNWIND $relationships AS row
    MATCH (supplier:Company {company_id: toString(row.supplier_id)})
    MATCH (customer:Company {company_id: toString(row.customer_id)})
    MERGE (supplier)-[r:SUPPLIES_TO {edge_id: toInteger(row.edge_id)}]->(customer)
    SET r.relationship_type = row.relationship_type,
        r.source = row.source,
        r.url = row.url,
        r.what = row.what,
        r.source_year = row.source_year,
        r.mentions_number = row.mentions_number,
        r.capacity_mw = row.capacity_mw
    """
    tx.run(query, relationships=relationships)


def main():
    # Convert missing values to None for Neo4j
    companies = nodes.astype(object).where(pd.notna(nodes), None).to_dict("records")
    relationships = edges.astype(object).where(pd.notna(edges), None).to_dict("records")

    with driver.session(database="neo4j") as session:
        print("Importing companies...")
        session.execute_write(import_companies, companies)

        print("Importing supply-chain relationships...")
        session.execute_write(import_relationships, relationships)

    print("Import completed successfully!")
    print("Companies:", len(nodes))
    print("Relationships:", len(edges))


if __name__ == "__main__":
    try:
        main()
    finally:
        driver.close()
