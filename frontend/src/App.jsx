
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

function App() {
  const [companies, setCompanies] = useState(0);
  const [suppliers, setSuppliers] = useState(0);
  const [customers, setCustomers] = useState(0);
  const [relationships, setRelationships] = useState(0);
  const [disruptions, setDisruptions] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard() {
    setLoading(true);
    setError("");

    try {
      const [
        companyRes,
        supplierRes,
        customerRes,
        relationshipRes,
        disruptionRes,
        predictionRes,
      ] = await Promise.all([
        fetch(`${API}/companies`),
        fetch(`${API}/suppliers`),
        fetch(`${API}/customers`),
        fetch(`${API}/relationships`),
        fetch(`${API}/disruptions`),
        fetch(`${API}/risk-predictions`),
      ]);

      const responses = [
        companyRes,
        supplierRes,
        customerRes,
        relationshipRes,
        disruptionRes,
        predictionRes,
      ];

      if (responses.some((response) => !response.ok)) {
        throw new Error("Backend API returned an error.");
      }

      const [
        companyData,
        supplierData,
        customerData,
        relationshipData,
        disruptionData,
        predictionData,
      ] = await Promise.all(responses.map((response) => response.json()));

      setCompanies(companyData.total_records ?? 0);
      setSuppliers(supplierData.total_suppliers ?? 0);
      setCustomers(customerData.total_customers ?? 0);
      setRelationships(relationshipData.total_relationships ?? 0);
      setDisruptions(disruptionData.data ?? []);
      setPredictions(predictionData.data ?? []);
    } catch (err) {
      setError("Unable to connect to the backend. Please check whether FastAPI is running.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  const riskData = [
    { name: "High", value: predictions.filter((p) => p.risk_level === "High").length },
    { name: "Medium", value: predictions.filter((p) => p.risk_level === "Medium").length },
    { name: "Low", value: predictions.filter((p) => p.risk_level === "Low").length },
  ];

  const riskColors = ["#ef4444", "#f59e0b", "#22c55e"];

  const activityData = [
    { name: "Suppliers", total: suppliers },
    { name: "Customers", total: customers },
    { name: "Relationships", total: relationships },
  ];

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon"><Activity size={25} /></div>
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
            <ShieldCheck size={19} /> Risk Predictions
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
            <p>Monitor your supply chain network and potential risks.</p>
          </div>
          <button className="refresh-btn" onClick={loadDashboard}>
            <RefreshCw size={16} /> Refresh Data
          </button>
        </header>

        {error && <div className="error-message">{error}</div>}

        <section className="stats-grid" id="overview">
          <StatCard icon={<Factory />} title="Total Records" value={companies} color="blue" />
          <StatCard icon={<Truck />} title="Total Suppliers" value={suppliers} color="purple" />
          <StatCard icon={<Users />} title="Total Customers" value={customers} color="green" />
          <StatCard icon={<Network />} title="Relationships" value={relationships} color="orange" />
        </section>

        <section className="charts-grid" id="network">
          <div className="panel">
            <div className="panel-heading">
              <div>
                <h3>Supply Chain Overview</h3>
                <p>Records retrieved from the dataset</p>
              </div>
              <Activity size={20} />
            </div>
            <div className="chart-container">
              {loading ? <p>Loading chart...</p> : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={activityData}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="total" fill="#6366f1" radius={[7, 7, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="panel" id="risk">
            <div className="panel-heading">
              <div>
                <h3>Risk Distribution</h3>
                <p>Demo prediction categories</p>
              </div>
              <ShieldCheck size={20} />
            </div>
            <div className="chart-container">
              {loading ? <p>Loading chart...</p> : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={riskData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={55}
                      outerRadius={90}
                      paddingAngle={4}
                    >
                      {riskData.map((entry, index) => (
                        <Cell key={entry.name} fill={riskColors[index]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
            <div className="risk-legend">
              {riskData.map((item, index) => (
                <span key={item.name}>
                  <i style={{ background: riskColors[index] }}></i>
                  {item.name}: {item.value}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="bottom-grid">
          <div className="panel" id="disruptions">
            <div className="panel-heading">
              <div>
                <h3>Recent Disruptions</h3>
                <p>Sample events for dashboard demonstration</p>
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
                        <span className={`severity ${item.severity.toLowerCase()}`}>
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
                <h3>Risk Predictions</h3>
                <p>Demo values, not actual ML results</p>
              </div>
              <ShieldCheck size={20} />
            </div>

            <div className="prediction-list">
              {predictions.map((item, index) => (
                <div className="prediction-item" key={index}>
                  <div>
                    <strong>{item.company}</strong>
                    <span>{item.estimated_delay_days} estimated delay days</span>
                  </div>
                  <span className={`severity ${item.risk_level.toLowerCase()}`}>
                    {item.risk_level}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <footer>
          AtmoGraph © 2026 | Supply Chain Ripple Effect Predictor
          <span>Data dashboard prototype</span>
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
