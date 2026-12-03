import { useState } from "react";
import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { getCurrentUser, setCurrentUser } from "./api.js";
import LoginPage from "./pages/LoginPage.jsx";
import EmployeeDashboard from "./pages/EmployeeDashboard.jsx";
import ApproverDashboard from "./pages/ApproverDashboard.jsx";
import ClaimForm from "./pages/ClaimForm.jsx";
import ClaimDetail from "./pages/ClaimDetail.jsx";

export default function App() {
  const [user, setUser] = useState(getCurrentUser());
  const navigate = useNavigate();

  function login(selectedUser) {
    setCurrentUser(selectedUser);
    setUser(selectedUser);
    navigate("/");
  }

  function logout() {
    setCurrentUser(null);
    setUser(null);
    navigate("/");
  }

  if (!user) {
    return <LoginPage onLogin={login} />;
  }

  const isEmployee = user.role === "EMPLOYEE";

  return (
    <div>
      <header className="header">
        <Link to="/" className="brand">Reimbursements</Link>
        <div>
          <span className="muted">
            {user.name} · {isEmployee ? "Employee" : "Approver"}
          </span>
          <button className="link-button" onClick={logout}>Switch user</button>
        </div>
      </header>

      <main className="page">
        <Routes>
          <Route path="/" element={isEmployee ? <EmployeeDashboard /> : <ApproverDashboard />} />
          {isEmployee && <Route path="/claims/new" element={<ClaimForm />} />}
          {isEmployee && <Route path="/claims/:id/edit" element={<ClaimForm />} />}
          <Route path="/claims/:id" element={<ClaimDetail user={user} />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  );
}
