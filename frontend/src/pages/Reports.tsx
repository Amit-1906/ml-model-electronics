import PageHeader from "../components/PageHeader";

export default function Reports() {
  return (
    <div>
      <PageHeader title="Reports" subtitle="Technical report generation" />
      <div className="card-pad">
        <p className="text-sm text-slate-500 dark:text-slate-400">The platform records training runs, model performance, fault events and prediction history in PostgreSQL. A full technical report (problem statement, methodology, experimental results, discussion, limitations) is maintained in <code className="mx-1 rounded bg-slate-100 px-1 dark:bg-navy-800">research/reports/</code> and can be exported as PDF.</p>
        <ul className="mt-4 space-y-2 text-sm">
          <li>• <span className="font-medium">Research report:</span> research/reports/TECHNICAL_REPORT.md</li>
          <li>• <span className="font-medium">Dataset documentation:</span> research/dataset_documentation/</li>
          <li>• <span className="font-medium">Experiment logs:</span> research/experiments/</li>
          <li>• <span className="font-medium">Model comparison JSON:</span> ml/model_registry/artifacts/registry_index.json</li>
        </ul>
      </div>
    </div>
  );
}
