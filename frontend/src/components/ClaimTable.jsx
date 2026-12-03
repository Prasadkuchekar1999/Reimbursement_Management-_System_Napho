import { useNavigate } from "react-router-dom";
import { formatDate, formatMoney } from "../utils.js";
import StatusBadge from "./StatusBadge.jsx";

export default function ClaimTable({ claims, showEmployee = false }) {
  const navigate = useNavigate();

  if (claims.length === 0) {
    return <p className="muted empty">No claims here.</p>;
  }

  return (
    <table className="table">
      <thead>
        <tr>
          <th>#</th>
          <th>Title</th>
          {showEmployee && <th>Employee</th>}
          <th>Category</th>
          <th>Expense date</th>
          <th className="right">Claimed</th>
          <th className="right">Approved</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {claims.map((claim) => (
          <tr key={claim.id} className="clickable" onClick={() => navigate(`/claims/${claim.id}`)}>
            <td>{claim.id}</td>
            <td>{claim.title}</td>
            {showEmployee && <td>{claim.employee_name}</td>}
            <td>{claim.category_label}</td>
            <td>{formatDate(claim.expense_date)}</td>
            <td className="right">{formatMoney(claim.amount)}</td>
            <td className="right">{formatMoney(claim.approved_amount)}</td>
            <td><StatusBadge claim={claim} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
