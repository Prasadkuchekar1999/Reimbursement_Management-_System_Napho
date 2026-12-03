import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import ClaimTable from "../components/ClaimTable.jsx";

const TABS = [
  { key: "ALL", label: "All" },
  { key: "DRAFT", label: "Drafts" },
  { key: "SUBMITTED", label: "Submitted" },
  { key: "APPROVED", label: "Approved" },
  { key: "REJECTED", label: "Rejected" },
  { key: "PAID", label: "Paid" },
];

export default function EmployeeDashboard() {
  const [claims, setClaims] = useState([]);
  const [tab, setTab] = useState("ALL");
  const [error, setError] = useState("");

  useEffect(() => {
    api("/claims/")
      .then(setClaims)
      .catch((err) => setError(err.message));
  }, []);

  function countFor(key) {
    return key === "ALL" ? claims.length : claims.filter((c) => c.status === key).length;
  }

  const visibleClaims = tab === "ALL" ? claims : claims.filter((c) => c.status === tab);

  return (
    <div>
      <div className="title-row">
        <h2>My claims</h2>
        <Link to="/claims/new" className="button primary">+ New claim</Link>
      </div>

      {error && <p className="error">{error}</p>}

      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t.key}
            className={tab === t.key ? "tab active" : "tab"}
            onClick={() => setTab(t.key)}
          >
            {t.label} ({countFor(t.key)})
          </button>
        ))}
      </div>

      <ClaimTable claims={visibleClaims} />
    </div>
  );
}
