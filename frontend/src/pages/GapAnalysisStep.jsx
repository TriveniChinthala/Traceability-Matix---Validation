import { useEffect, useState } from "react";
import GapAlert from "../components/GapAlert";
import { getMappingResults } from "../services/api";

function GapAnalysisStep() {
  const [mappingResults, setMappingResults] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadGapData() {
      try {
        const result = await getMappingResults();
        if (isMounted) {
          setMappingResults(result);
        }
      } catch (mappingError) {
        console.error(mappingError);
        if (isMounted) {
          setError("Traceability gaps could not be refreshed from the mapping engine.");
        }
      }
    }

    loadGapData();

    return () => {
      isMounted = false;
    };
  }, []);

  const gaps = mappingResults?.gaps;
  const unmappedCount = gaps?.unmapped_requirements.length ?? 0;
  const missingCoverageCount = gaps?.missing_downstream_mappings.length ?? 0;
  const orphanCount = gaps?.orphan_validation_artifacts.length ?? 0;
  const lowConfidenceCount = gaps?.low_confidence_mappings.length ?? 0;
  const traceGapCount =
    (gaps?.forward_trace_gaps?.length ?? 0) +
    (gaps?.pq_backward_trace_gaps?.length ?? 0);

  return (
    <section className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-950">Gap Analysis</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Compliance risks are summarized from the requirement-level traceability engine.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm font-medium text-rose-700">
          {error}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <GapAlert
          severity={unmappedCount ? "warning" : "success"}
          title={`${unmappedCount} unmapped requirements`}
          description={
            unmappedCount
              ? "These requirements do not yet connect to the next lifecycle document."
              : "Every upstream requirement has a next-step lifecycle link."
          }
        />
        <GapAlert
          severity={missingCoverageCount || orphanCount ? "warning" : "success"}
          title={`${missingCoverageCount + orphanCount} coverage gaps`}
          description={
            missingCoverageCount || orphanCount
              ? "Some downstream items are missing a parent requirement or expected coverage."
              : "No orphan downstream items or missing coverage were found."
          }
        />
        <GapAlert
          severity={traceGapCount ? "warning" : "success"}
          title={`${traceGapCount} trace chain gaps`}
          description={
            traceGapCount
              ? "One or more RTM chains break before reaching the full lifecycle."
              : "Forward and backward trace chains are complete."
          }
        />
        <GapAlert
          severity={lowConfidenceCount ? "warning" : "success"}
          title={`${lowConfidenceCount} mapping confidence warnings`}
          description={
            lowConfidenceCount
              ? "These links matched weakly and should be reviewed before approval."
              : "No weak semantic links are currently flagged."
          }
        />
      </div>
    </section>
  );
}

export default GapAnalysisStep;
