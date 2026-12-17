import { Routes, Route, Link } from "react-router-dom";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Datasets from "./pages/Datasets";
import DataUpload from "./pages/DataUpload";
import DataPreprocessing from "./pages/DataPreprocessing";
import SignalLab from "./pages/SignalLab";
import FaultDetection from "./pages/FaultDetection";
import ModelLab from "./pages/ModelLab";
import ModelEvaluation from "./pages/ModelEvaluation";
import ModelComparison from "./pages/ModelComparison";
import PredictionHistory from "./pages/PredictionHistory";
import HardwareMonitoring from "./pages/HardwareMonitoring";
import Settings from "./pages/Settings";
import Analytics from "./pages/Analytics";
import Reports from "./pages/Reports";

function NotFound() {
  return (
    <div className="card-pad mx-auto max-w-md py-12 text-center">
      <h2 className="text-lg font-bold text-charcoal-900">Route not found</h2>
      <p className="mt-1 text-sm text-charcoal-500">
        The requested view does not exist in this workspace.
      </p>
      <Link to="/" className="btn mt-4">Return to Overview</Link>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/*"
        element={
          <Layout>
            <Routes>
              <Route path="/" element={<Overview />} />
              <Route path="/datasets" element={<Datasets />} />
              <Route path="/upload" element={<DataUpload />} />
              <Route path="/preprocessing" element={<DataPreprocessing />} />
              <Route path="/signal" element={<SignalLab />} />
              <Route path="/faults" element={<FaultDetection />} />
              <Route path="/models" element={<ModelLab />} />
              <Route path="/evaluation" element={<ModelEvaluation />} />
              <Route path="/compare" element={<ModelComparison />} />
              <Route path="/predictions" element={<PredictionHistory />} />
              <Route path="/hardware" element={<HardwareMonitoring />} />
              <Route path="/settings" element={<Settings />} />
              {/* Backwards-compatible aliases */}
              <Route path="/live" element={<HardwareMonitoring />} />
              <Route path="/devices" element={<HardwareMonitoring />} />
              <Route path="/sites" element={<HardwareMonitoring />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </Layout>
        }
      />
    </Routes>
  );
}
