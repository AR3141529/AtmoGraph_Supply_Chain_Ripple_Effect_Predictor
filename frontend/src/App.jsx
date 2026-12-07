
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Network,
  Truck,
  AlertTriangle,
  Activity,
  RefreshCw,
  Factory,
  Users,
  ShieldCheck,
} from "lucide-react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from "recharts";

import "./App.css";

const API = "http://127.0.0.1:8000";

const riskColors = {
  Critical: "#dc2626",
  High: "#ef4444",
  Moderate: "#f59e0b",
  Low: "#22c55e",
};

function App() {
  const [companies, setCompanies] = useState(0);
  const [suppliers, setSuppliers] = useState(0);
  const [customers, setCustomers] = useState(0);
  const [relationships, setRelationships] = useState(0);

  const [disruptions, setDisruptions] = useState([]);
  const [riskCompanies, setRiskCompanies] = useState([]);
  const [topCompanies, setTopCompanies] = useState([]);
  const [riskSummary, setRiskSummary] = useState(null);
  const [modelEvaluation, setModelEvaluation] = useState([]);
  const [scenarioResults, setScenarioResults] = useState([]);
  const [selectedDisruption, setSelectedDisruption] = useState("All");
  const [selectedIndustry, setSelectedIndustry] = useState("All");
  // Member 2 - Ripple Effect Analysis
  const [selectedCompany, setSelectedCompany] = useState("nvda");
  const [rippleData, setRippleData] = useState(null);
  const [rippleLoading, setRippleLoading] = useState(false);
  const [rippleError, setRippleError] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard() {
    setLoading(true);
    setError("");

    try {
      const endpoints = [
        "/companies",
        "/suppliers",
        "/customers",
        "/relationships",
        "/disruptions",
        "/risk/companies?limit=500",
        "/risk/top-companies",
        "/risk/summary",
        "/risk/model-evaluation",
        "/risk/scenarios?limit=500",
      ];

      const responses = await Promise.all(
        endpoints.map((endpoint) => fetch(`${API}${endpoint}`))
      );

      if (responses.some((response) => !response.ok)) {
        throw new Error("One or more API requests failed.");
      }

      const data = await Promise.all(
        responses.map((response) => response.json())
      );

      setCompanies(data[0].total_records ?? 0);
      setSuppliers(data[1].total_suppliers ?? 0);
      setCustomers(data[2].total_customers ?? 0);
      setRelationships(data[3].total_relationships ?? 0);

      setDisruptions(data[4].data ?? []);
      setRiskCompanies(data[5].data ?? []);
      setTopCompanies(data[6].data ?? []);
      setRiskSummary(data[7]);
      setModelEvaluation(data[8].data ?? []);
      setScenarioResults(data[9].data ?? []);

    } catch (err) {
      console.error(err);
      setError(
        "Unable to load dashboard data. Check whether FastAPI is running."
      );
    } finally {
      setLoading(false);
    }
  }
// Member 2 - Fetch ripple-effect analysis from Neo4j
async function loadRippleEffect(companyId = selectedCompany) {
  setRippleLoading(true);
  setRippleError("");

  try {
    const response = await fetch(
      `${API}/graph/ripple/${companyId}`
    );

    if (!response.ok) {
      throw new Error("Unable to fetch ripple-effect data.");
    }

    const data = await response.json();
    setRippleData(data);
  } catch (err) {
    console.error(err);
    setRippleError(err.message);
  } finally {
    setRippleLoading(false);
  }
}
  useEffect(() => {
    loadDashboard();
  }, []);

  const riskData = ["Critical", "High", "Moderate", "Low"].map((tier) => ({
    name: tier,
    value: riskCompanies.filter(
      (company) => company.risk_tier === tier
    ).length,
  }));
const disruptionTypes = [
  "All",
  ...new Set(scenarioResults.map((item) => item.disruption_type_std)),
];

const industries = [
  "All",
  ...new Set(scenarioResults.map((item) => item.industry)),
];

const filteredScenarios = scenarioResults.filter((item) => {
  const disruptionMatch =
    selectedDisruption === "All" ||
    item.disruption_type_std === selectedDisruption;

  const industryMatch =
    selectedIndustry === "All" ||
    item.industry === selectedIndustry;

  return disruptionMatch && industryMatch;
});
  const activityData = [
    { name: "Suppliers", total: suppliers },
    { name: "Customers", total: customers },
    { name: "Relationships", total: relationships },
  ];

  const classifier = modelEvaluation.find(
    (item) => item.model === "Logistic Regression"
  );

  const regressor = modelEvaluation.find(
    (item) => item.model === "Ridge"
  );

  function tierColor(tier) {
    return riskColors[tier] || "#64748b";
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Activity size={25} />
          </div>
          <div>
            <h2>AtmoGraph</h2>
            <span>Supply Chain Intelligence</span>
          </div>
        </div>

        <p className="menu-label">MAIN MENU</p>

        <nav>
          <a className="nav-link active" href="#overview">
            <LayoutDashboard size={19} /> Overview
          </a>

          <a className="nav-link" href="#network">
            <Network size={19} /> Supply Network
          </a>

          <a className="nav-link" href="#disruptions">
            <AlertTriangle size={19} /> Disruptions
          </a>

          <a className="nav-link" href="#risk">
            <ShieldCheck size={19} /> Risk Analysis
          </a>

          <a className="nav-link" href="#scenarios">
            <Activity size={19} /> Scenario Analysis
          </a>

          <a className="nav-link" href="#ripple-analysis">
            <Network size={19} /> Ripple Effect Analysis
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="status-dot"></div>
          <div>
            <strong>AtmoGraph API</strong>
            <span>Dashboard connection</span>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <h1>Dashboard Overview</h1>
            <p>
              Monitor supply-chain relationships and company risk analysis.
            </p>
          </div>

          <button className="refresh-btn" onClick={loadDashboard}>
            <RefreshCw size={16} /> Refresh Data
          </button>
        </header>

        {error && <div className="error-message">{error}</div>}

        <section className="stats-grid" id="overview">
          <StatCard
            icon={<Factory />}
            title="Total Records"
            value={companies}
            color="blue"
          />

          <StatCard
            icon={<Truck />}
            title="Total Suppliers"
            value={suppliers}
            color="purple"
          />

          <StatCard
            icon={<Users />}
            title="Total Customers"
            value={customers}
            color="green"
          />

          <StatCard
            icon={<Network />}
            title="Relationships"
            value={relationships}
            color="orange"
          />
        </section>

        <section className="stats-grid">
          <StatCard
            icon={<ShieldCheck />}
            title="Companies Risk Scored"
            value={riskSummary?.network?.companies ?? riskCompanies.length}
            color="blue"
          />

          <StatCard
            icon={<AlertTriangle />}
            title="Critical Companies"
            value={riskData[0].value}
            color="orange"
          />

          <StatCard
            icon={<Activity />}
            title="Best Classifier ROC-AUC"
            value={
              riskSummary?.best_classifier_roc_auc != null
                ? riskSummary.best_classifier_roc_auc.toFixed(3)
                : "N/A"
            }
            color="purple"
          />

          <StatCard
            icon={<ShieldCheck />}
            title="Critical Network Nodes"
            value={riskSummary?.network?.n_critical ?? 0}
            color="green"
          />
        </section>

        <section className="charts-grid" id="network">
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h3>Supply Chain Overview</h3>
                <p>Records retrieved from the existing dataset</p>
              </div>
              <Activity size={20} />
            </div>

            <div className="chart-container">
              {loading ? (
                <p>Loading chart...</p>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={activityData}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                    />
                    <XAxis dataKey="name" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar
                      dataKey="total"
                      fill="#6366f1"
                      radius={[7, 7, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="panel" id="risk">
            <div className="panel-heading">
              <div>
                <h3>Company Risk Distribution</h3>
                <p>Member 3 risk-analysis results</p>
              </div>
              <ShieldCheck size={20} />
            </div>

            <div className="chart-container">
              {loading ? (
                <p>Loading chart...</p>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={riskData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={50}
                      outerRadius={90}
                      paddingAngle={4}
                    >
                      {riskData.map((entry) => (
                        <Cell
                          key={entry.name}
                          fill={tierColor(entry.name)}
                        />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>

            <div className="risk-legend">
              {riskData.map((item) => (
                <span key={item.name}>
                  <i style={{ background: tierColor(item.name) }}></i>
                  {item.name}: {item.value}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="bottom-grid">
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h3>Top 25 Risky Companies</h3>
                <p>Ranked using Member 3 risk scores</p>
              </div>
              <ShieldCheck size={20} />
            </div>

            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Company</th>
                    <th>Sector</th>
                    <th>Risk Score</th>
                    <th>Risk Level</th>
                  </tr>
                </thead>

                <tbody>
                  {topCompanies.map((company) => (
                    <tr key={company.node_id}>
                      <td>{company.rank}</td>
                      <td>{company.company}</td>
                      <td>{company.sector}</td>
                      <td>
                        {Number(company.risk_score).toFixed(2)}
                      </td>
                      <td>
                        <span
                          className="severity"
                          style={{
                            background: `${tierColor(company.risk_tier)}20`,
                            color: tierColor(company.risk_tier),
                          }}
                        >
                          {company.risk_tier}
                        </span>
                      </td>
                    </tr>
                  ))}

                  {!loading && topCompanies.length === 0 && (
                    <tr>
                      <td colSpan="5">No company risk results available.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h3>Model Performance</h3>
                <p>Member 3 model evaluation results</p>
              </div>
              <Activity size={20} />
            </div>

            {classifier ? (
              <div className="prediction-list">
                <div className="prediction-item">
                  <div>
                    <strong>Best Classifier</strong>
                    <span>{classifier.model}</span>
                  </div>
                  <strong>
                    {Number(classifier.roc_auc).toFixed(4)}
                  </strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>ROC-AUC</strong>
                    <span>Classifier evaluation</span>
                  </div>
                  <strong>
                    {Number(classifier.roc_auc).toFixed(4)}
                  </strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>PR-AUC</strong>
                    <span>Precision-recall evaluation</span>
                  </div>
                  <strong>
                    {Number(classifier.pr_auc).toFixed(4)}
                  </strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>Accuracy</strong>
                    <span>Classification accuracy</span>
                  </div>
                  <strong>
                    {Number(classifier.accuracy).toFixed(4)}
                  </strong>
                </div>

                {regressor && (
                  <div className="prediction-item">
                    <div>
                      <strong>Best Regressor</strong>
                      <span>
                        {regressor.model} · R²
                      </span>
                    </div>
                    <strong>
                      {Number(regressor.R2).toFixed(4)}
                    </strong>
                  </div>
                )}
              </div>
            ) : (
              <p>
                {loading
                  ? "Loading model results..."
                  : "Model evaluation unavailable."}
              </p>
            )}
          </div>
        </section>

        <section className="bottom-grid" id="disruptions">
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h3>Disruption Events</h3>
                <p>Existing sample events — not live NLP detections</p>
              </div>
              <AlertTriangle size={20} />
            </div>

            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Event</th>
                    <th>Location</th>
                    <th>Sector</th>
                    <th>Severity</th>
                  </tr>
                </thead>

                <tbody>
                  {disruptions.map((item) => (
                    <tr key={item.id}>
                      <td>{item.event}</td>
                      <td>{item.location}</td>
                      <td>{item.sector}</td>
                      <td>
                        <span
                          className={`severity ${
                            item.severity.toLowerCase()
                          }`}
                        >
                          {item.severity}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <div className="panel-heading">
              <div>
                <h3>Risk Analysis Summary</h3>
                <p>Overall model and network findings</p>
              </div>
              <ShieldCheck size={20} />
            </div>

            {riskSummary ? (
              <div className="prediction-list">
                <div className="prediction-item">
                  <div>
                    <strong>Riskiest Disruption</strong>
                    <span>Highest average risk category</span>
                  </div>
                  <strong>{riskSummary.riskiest_disruption_type}</strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>Riskiest Industry</strong>
                    <span>Highest risk industry</span>
                  </div>
                  <strong>{riskSummary.riskiest_industry}</strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>Riskiest Region</strong>
                    <span>Highest risk region</span>
                  </div>
                  <strong>{riskSummary.riskiest_region}</strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>Network Relationships</strong>
                    <span>Companies and links</span>
                  </div>
                  <strong>
                    {riskSummary.network?.links ?? 0}
                  </strong>
                </div>

                <div className="prediction-item">
                  <div>
                    <strong>NLP Reports Scored</strong>
                    <span>Available report risk scores</span>
                  </div>
                  <strong>
                    {riskSummary.nlp_reports_scored ?? 0}
                  </strong>
                </div>
              </div>
            ) : (
              <p>Loading summary...</p>
            )}
          </div>
        </section>

<section className="panel" id="scenarios">
  <div className="panel-heading">
    <div>
      <h3>Interactive Scenario Analysis</h3>
      <p>Explore predicted supply-chain risk under different scenarios</p>
    </div>
    <AlertTriangle size={20} />
  </div>

  <div style={{
    display: "flex",
    gap: "15px",
    flexWrap: "wrap",
    marginBottom: "20px"
  }}>
    <label>
      Disruption Type
      <select
        value={selectedDisruption}
        onChange={(e) => setSelectedDisruption(e.target.value)}
        style={{ display: "block", padding: "10px", marginTop: "6px" }}
      >
        {disruptionTypes.map((type) => (
          <option key={type} value={type}>{type}</option>
        ))}
      </select>
    </label>

    <label>
      Industry
      <select
        value={selectedIndustry}
        onChange={(e) => setSelectedIndustry(e.target.value)}
        style={{ display: "block", padding: "10px", marginTop: "6px" }}
      >
        {industries.map((industry) => (
          <option key={industry} value={industry}>{industry}</option>
        ))}
      </select>
    </label>
  </div>

  <p style={{ marginBottom: "15px", color: "#64748b" }}>
    Showing {filteredScenarios.length} scenario records
  </p>

  <div className="table-wrapper">
    <table>
      <thead>
        <tr>
          <th>Disruption</th>
          <th>Industry</th>
          <th>Region</th>
          <th>Tier</th>
          <th>Backup</th>
          <th>High Risk Probability</th>
          <th>Predicted Impact</th>
          <th>Risk Level</th>
        </tr>
      </thead>

      <tbody>
        {filteredScenarios.slice(0, 50).map((item, index) => (
          <tr key={index}>
            <td>{item.disruption_type_std}</td>
            <td>{item.industry}</td>
            <td>{item.supplier_region}</td>
            <td>{item.supplier_tier}</td>
            <td>{item.has_backup_supplier ? "Yes" : "No"}</td>
            <td>{(item.p_high_risk * 100).toFixed(2)}%</td>
            <td>{(item.predicted_impact * 100).toFixed(2)}%</td>
            <td>
              <span
                className="severity"
                style={{
                  background: `${tierColor(item.scenario_tier)}20`,
                  color: tierColor(item.scenario_tier)
                }}
              >
                {item.scenario_tier}
              </span>
            </td>
          </tr>
        ))}

        {filteredScenarios.length === 0 && (
          <tr>
            <td colSpan="8">No matching scenarios found.</td>
          </tr>
        )}
      </tbody>
    </table>
  </div>
</section>

        {/* Member 2 - Neo4j Ripple Effect Analysis */}
        <section className="panel" id="ripple-analysis">
          <div className="panel-heading">
            <div>
              <h3>Supply Chain Ripple Effect Analysis</h3>
              <p>Real-time downstream impact analysis using Neo4j</p>
            </div>
            <Network size={20} />
          </div>

          <div style={{ display: "flex", gap: "12px", marginBottom: "20px", flexWrap: "wrap" }}>
            <select
              value={selectedCompany}
              onChange={(e) => setSelectedCompany(e.target.value)}
              style={{ padding: "10px", borderRadius: "8px", minWidth: "180px" }}
            >
              <option value="nvda">Nvidia</option>
              <option value="amzn">Amazon</option>
              <option value="msft">Microsoft</option>
              <option value="dell">Dell Technologies</option>
              <option value="googl">Alphabet</option>
            </select>

            <button
              className="refresh-btn"
              onClick={() => loadRippleEffect(selectedCompany)}
              disabled={rippleLoading}
            >
              {rippleLoading ? "Analyzing..." : "Analyze Ripple Effect"}
            </button>
          </div>

          {rippleError && (
            <div className="error-message">{rippleError}</div>
          )}

          {rippleLoading && <p>Analyzing supply-chain network...</p>}

          {rippleData && !rippleLoading && (
            <>
              <div className="stats-grid">
                <StatCard
                  icon={<Factory />}
                  title="Source Company"
                  value={rippleData.source.name}
                  color="blue"
                />
                <StatCard
                  icon={<Users />}
                  title="Total Affected Companies"
                  value={rippleData.total_affected}
                  color="purple"
                />
              </div>

              <h4 style={{ margin: "20px 0 12px" }}>
                Ripple Effect by Level
              </h4>

              <div className="stats-grid">
                {[1, 2, 3, 4, 5].map((level) => (
                  <StatCard
                    key={level}
                    icon={<Network />}
                    title={`Level ${level}`}
                    value={rippleData.level_summary[String(level)] ?? 0}
                    color="orange"
                  />
                ))}
              </div>

              <h4 style={{ margin: "24px 0 12px" }}>
                Affected Companies
              </h4>

              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Company</th>
                      <th>Company ID</th>
                      <th>Ticker</th>
                      <th>Sector</th>
                      <th>Ripple Level</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rippleData.affected_companies.map((company) => (
                      <tr key={`${company.company_id}-${company.ripple_level}`}>
                        <td>{company.company_name}</td>
                        <td>{company.company_id}</td>
                        <td>{company.ticker || "N/A"}</td>
                        <td>{company.sector || "N/A"}</td>
                        <td>
                          <span className="severity">
                            Level {company.ripple_level}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>

        <footer>
          AtmoGraph © 2026 | Supply Chain Ripple Effect Predictor
          <span>Risk results: Member 3 analysis</span>
        </footer>
      </main>
    </div>
  );
}

function StatCard({ icon, title, value, color }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${color}`}>{icon}</div>
      <div>
        <p>{title}</p>
        <h2>{value.toLocaleString()}</h2>
      </div>
    </div>
  );
}

export default App;
