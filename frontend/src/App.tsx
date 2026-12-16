import { Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import LiveMonitoring from "./pages/LiveMonitoring";
import FaultDetection from "./pages/FaultDetection";
import SignalLab from "./pages/SignalLab";
import Sites from "./pages/Sites";
import Devices from "./pages/Devices";
import Analytics from "./pages/Analytics";
import Datasets from "./pages/Datasets";
import ModelLab from "./pages/ModelLab";
import ModelComparison from "./pages/ModelComparison";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";

function Guard({ children }: { children: JSX.Element }) {
  const token = localStorage.getItem("pv-token");
  if (!token) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/*" element={<Guard><Layout><Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/live" element={<LiveMonitoring />} />
        <Route path="/faults" element={<FaultDetection />} />
        <Route path="/signal" element={<SignalLab />} />
        <Route path="/sites" element={<Sites />} />
        <Route path="/devices" element={<Devices />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/datasets" element={<Datasets />} />
        <Route path="/models" element={<ModelLab />} />
        <Route path="/compare" element={<ModelComparison />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/settings" element={<Settings />} />
      </Routes></Layout></Guard>} />
    </Routes>
  );
}
