
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")

driver = GraphDatabase.driver(
    URI,
    auth=(USERNAME, PASSWORD)
)

def test_connection():
    try:
        driver.verify_connectivity()
        print("Connected to AtmoGraph Neo4j Database Successfully!")
    except Exception as e:
        print("Connection failed:", e)

if __name__ == "__main__":
    test_connection()
    driver.close()
