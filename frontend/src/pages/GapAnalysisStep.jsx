import { useEffect, useState } from "react";
import GapAlert from "../components/GapAlert";
import { getMappingResults } from "../services/api";

function GapDetailTable({ title, rows, emptyText }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-200 px-5 py-4">
        <h3 className="text-base font-semibold text-slate-950">{title}</h3>
      </div>
      {rows.length ? (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200">
            <thead className="bg-slate-50">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Category
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Requirement
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Problem
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Statement
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row, index) => (
                <tr key={`${row.id}-${index}`} className="hover:bg-slate-50">
                  <td className="whitespace-nowrap px-4 py-3 text-sm font-semibold text-slate-700">
                    {row.categoryLabel || "-"}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm font-semibold text-cyan-800">
                    {row.id}
                  </td>
                  <td className="px-4 py-3 text-sm font-medium text-amber-800">
                    {row.problem}
                  </td>
                  <td className="px-4 py-3 text-sm leading-6 text-slate-700">
                    {row.text}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="px-5 py-6 text-sm text-slate-500">{emptyText}</p>
      )}
    </div>
  );
}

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
  const unmappedRows = (gaps?.unmapped_requirements || []).map((gap) => ({
    categoryLabel: gap.category_label || gap.category,
    id: `${gap.document_type}-${gap.requirement_id}`.replace(`${gap.document_type}-`, ""),
    problem: "No mapped next lifecycle requirement",
    text: gap.text,
  }));
  const orphanRows = (gaps?.orphan_validation_artifacts || []).map((gap) => ({
    categoryLabel: gap.category_label || gap.category,
    id: `${gap.document_type}-${gap.requirement_id}`.replace(`${gap.document_type}-`, ""),
    problem: "No mapped upstream parent requirement",
    text: gap.text,
  }));
  const traceRows = [
    ...(gaps?.forward_trace_gaps || []).map((gap) => ({
      categoryLabel: gap.category_label || gap.category,
      id: gap.root_id,
      problem: `Forward chain missing ${gap.missing_types.join(", ")}`,
      text: gap.root_text,
    })),
    ...(gaps?.pq_backward_trace_gaps || []).map((gap) => ({
      categoryLabel: gap.category_label || gap.category,
      id: gap.root_id,
      problem: `Backward chain missing ${gap.missing_types.join(", ")}`,
      text: gap.root_text,
    })),
  ];
  const lowConfidenceRows = (gaps?.low_confidence_mappings || []).map((gap) => ({
    categoryLabel: gap.category_label || gap.category,
    id: `${gap.source_id} -> ${gap.target_id}`,
    problem: `Weak match score ${Math.round(gap.similarity * 100)}%`,
    text: gap.mapping_basis || gap.source_text,
  }));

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
              ? "At least one upstream requirement has no accepted link to the next lifecycle document."
              : "Every upstream requirement has a next-step lifecycle link."
          }
        />
        <GapAlert
          severity={missingCoverageCount || orphanCount ? "warning" : "success"}
          title={`${missingCoverageCount + orphanCount} coverage gaps`}
          description={
            missingCoverageCount || orphanCount
              ? "Some downstream requirements exist without a mapped upstream basis, or an upstream requirement has no downstream coverage."
              : "No orphan downstream items or missing coverage were found."
          }
        />
        <GapAlert
          severity={traceGapCount ? "warning" : "success"}
          title={`${traceGapCount} trace chain gaps`}
          description={
            traceGapCount
              ? "One or more RTM chains stop before completing the full URS-to-PQ or PQ-to-URS path."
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

      {gaps && (
        <div className="grid gap-4">
          <GapDetailTable
            title="Unmapped Upstream Requirements"
            rows={unmappedRows}
            emptyText="Every upstream requirement has a next lifecycle mapping."
          />
          <GapDetailTable
            title="Orphan Downstream Requirements"
            rows={orphanRows}
            emptyText="Every downstream requirement has a mapped upstream parent."
          />
          <GapDetailTable
            title="Broken Trace Chains"
            rows={traceRows}
            emptyText="Forward and backward trace chains are complete."
          />
          <GapDetailTable
            title="Low Confidence Semantic Links"
            rows={lowConfidenceRows}
            emptyText="No low-confidence semantic links are currently flagged."
          />
        </div>
      )}
    </section>
  );
}

export default GapAnalysisStep;
