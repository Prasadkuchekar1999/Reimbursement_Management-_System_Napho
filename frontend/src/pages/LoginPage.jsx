import { useEffect, useState } from "react";
import { api } from "../api.js";

// Mocked login: pick one of the demo users. No password.
export default function LoginPage({ onLogin }) {
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/users/")
      .then(setUsers)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="login">
      <h1>Reimbursements</h1>
      <p className="muted">Choose a demo user to continue.</p>
      {error && <p className="error">{error}</p>}

      <div className="user-list">
        {users.map((user) => (
          <button key={user.id} className="user-card" onClick={() => onLogin(user)}>
            <strong>{user.name}</strong>
            <span className="muted">
              {user.role === "EMPLOYEE" ? "Employee" : "Approver"} · {user.email}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
