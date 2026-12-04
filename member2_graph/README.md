# AtmoGraph - Member 2: Graph Database Module

## Project Overview
AtmoGraph predicts supply-chain disruptions
and identifies their impact on connected companies.

## Technologies Used
- Python
- Neo4j Graph Database
- Cypher Query Language
- Pandas
- Python Dotenv

## Module Responsibilities
1. Design the supply-chain graph.
2. Create Company, Product and Disruption nodes.
3. Establish relationships between companies.
4. Identify affected companies.
5. Calculate ripple-effect levels.

## Python Files
- connect.py: Connects Python with Neo4j.
- ripple_analysis.py: Finds downstream companies.
- disruption_analysis.py: Analyzes disruption impact.

## Database Structure
- Company
- Product
- Disruption

## Testing
Successfully tested using sample supply-chain records.

# AtmoGraph – Member 2: Graph Database & Ripple Analysis

## 1. Overview
This module manages the supply-chain graph database using Neo4j and Python. It analyzes how disruptions can affect connected companies across multiple supply-chain levels.

## 2. Technologies Used
- Python
- Neo4j Graph Database
- Cypher Query Language
- Pandas
- Neo4j Python Driver
- Python-dotenv

## 3. Dataset Details
- Companies: 382
- Supply-chain relationships: 556
- Source files: nodes_clean.csv and edges_clean.csv

## 4. Database Structure
### Nodes
- Company
- Disruption
- Product (sample schema)

### Relationships
- SUPPLIES_TO
- AFFECTS
- SUPPLIES (sample)
- PRODUCES (sample)
- STORES (sample)

## 5. Implemented Modules
1. Neo4j database connection
2. Company and relationship data import
3. Downstream ripple effect analysis
4. Disruption impact analysis
5. Ripple effect summary
6. Upstream supplier analysis
7. Downstream CSV report export
8. Upstream CSV report export
9. Combined impact report export

## 6. Test Scenario
- Source company: Nvidia
- Company ID: nvda
- Disruption ID: D_NVDA_001
- Disruption type: Transportation Delay
- Severity: High

Note: This is an illustrative test scenario, not a confirmed real-world disruption.

## 7. Analysis Results
### Downstream Impact
- Level 1: 18 companies
- Level 2: 59 companies
- Level 3: 9 companies
- Level 4: 10 companies
- Level 5: 6 companies
- Total: 102 companies

### Upstream Impact
- Level 1: 6 suppliers
- Level 2: 1 supplier
- Total: 7 suppliers

### Combined Report
- Downstream records: 102
- Upstream records: 7
- Total records: 109

## 8. Generated Reports
- data/nvidia_ripple_report.csv
- data/nvidia_upstream_report.csv
- data/nvidia_combined_impact_report.csv

## 9. How to Run
Run the Python scripts from the member2_graph directory:

```bash
python3 connect.py
python3 import_data.py
python3 ripple_analysis.py
python3 disruption_analysis.py
python3 ripple_summary.py
python3 upstream_analysis.py
python3 export_ripple_report.py
python3 export_upstream_report.py
python3 combined_impact_report.py
```

## 10. Conclusion
The Member 2 module successfully imports supply-chain data into Neo4j and performs upstream and downstream graph analysis. It generates CSV reports that can support further analysis and integration with the other project modules.
