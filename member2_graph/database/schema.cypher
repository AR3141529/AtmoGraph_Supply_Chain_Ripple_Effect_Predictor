
// Create unique ID constraints for graph nodes

CREATE CONSTRAINT company_id_unique IF NOT EXISTS
FOR (c:Company)
REQUIRE c.company_id IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.product_id IS UNIQUE;

// Create unique disruption ID constraint

CREATE CONSTRAINT disruption_id_unique IF NOT EXISTS
FOR (d:Disruption)
REQUIRE d.disruption_id IS UNIQUE;
