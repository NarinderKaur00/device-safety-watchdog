import { Navigate, Route, Routes } from "react-router-dom";
import { getToken } from "./api.js";
import Layout from "./components/Layout.jsx";
import Login from "./pages/Login.jsx";
import Overview from "./pages/Overview.jsx";
import Devices from "./pages/Devices.jsx";
import Investigate from "./pages/Investigate.jsx";
import EarlyWarning from "./pages/EarlyWarning.jsx";
import Evaluation from "./pages/Evaluation.jsx";
import Reports from "./pages/Reports.jsx";
import TeamBoard from "./pages/TeamBoard.jsx";
import AuditLog from "./pages/AuditLog.jsx";
import Observability from "./pages/Observability.jsx";

function Protected({ children }) {
  return getToken() ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<Protected><Layout /></Protected>}>
        <Route index element={<Overview />} />
        <Route path="devices" element={<Devices />} />
        <Route path="investigate" element={<Investigate />} />
        <Route path="early-warning" element={<EarlyWarning />} />
        <Route path="evaluation" element={<Evaluation />} />
        <Route path="reports" element={<Reports />} />
        <Route path="team" element={<TeamBoard />} />
        <Route path="audit" element={<AuditLog />} />
        <Route path="observability" element={<Observability />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
