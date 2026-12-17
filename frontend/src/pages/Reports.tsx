import PageHeader from "../components/PageHeader";

export default function Reports() {
  return (
    <div>
      <PageHeader
        title="Technical Reports"
        subtitle="Research documentation, dataset specifications, and experiment provenance"
      />
      <div className="card-pad space-y-3 text-sm text-charcoal-600">
        <p>
          All training runs, model performance metrics, fault events, and uploaded dataset profiles are persisted by the FastAPI backend. Repository technical documentation is maintained in:
        </p>
        <ul className="list-disc space-y-1.5 pl-5 font-mono text-xs text-charcoal-700">
          <li>research/reports/TECHNICAL_REPORT.md</li>
          <li>research/dataset_documentation/DATASETS.md</li>
          <li>research/experiments/EXPERIMENTAL_DESIGN.md</li>
          <li>ml/model_registry/artifacts/registry_index.json</li>
        </ul>
      </div>
    </div>
  );
}
