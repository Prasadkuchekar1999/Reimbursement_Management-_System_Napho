import { useEffect, useState } from "react";
import { api } from "../api.js";
import ClaimTable from "../components/ClaimTable.jsx";

export default function ApproverDashboard() {
  const [tab, setTab] = useState("pending"); // "pending" or "reviewed"
  const [claims, setClaims] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    api(`/claims/?tab=${tab}`)
      .then(setClaims)
      .catch((err) => setError(err.message));
  }, [tab]);

  return (
    <div>
      <h2>Claims to review</h2>

      <div className="tabs">
        <button className={tab === "pending" ? "tab active" : "tab"} onClick={() => setTab("pending")}>
          Pending review
        </button>
        <button className={tab === "reviewed" ? "tab active" : "tab"} onClick={() => setTab("reviewed")}>
          Reviewed
        </button>
      </div>

      {error && <p className="error">{error}</p>}
      <ClaimTable claims={claims} showEmployee />
    </div>
  );
}
