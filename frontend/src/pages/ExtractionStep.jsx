import RequirementTable from "../components/RequirementTable";

const lifecycleOrder = ["URS", "FRS", "DS", "IQ", "OQ", "PQ"];
const lifecycleRank = (documentType) => {
  const rank = lifecycleOrder.indexOf(documentType);
  return rank === -1 ? lifecycleOrder.length : rank;
};

function ExtractionStep({ uploadedFiles }) {
  const documents = uploadedFiles
    .filter((document) => lifecycleOrder.includes(document.documentType))
    .sort(
      (firstDocument, secondDocument) =>
        lifecycleRank(firstDocument.documentType) -
        lifecycleRank(secondDocument.documentType),
    );
  const requirementCount = documents.reduce(
    (total, document) => total + (document.requirements?.length || 0),
    0,
  );

  return (
    <section className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">
              Requirement Extraction
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Requirements found during upload are staged here for traceability review.
            </p>
          </div>
          <div className="rounded-md bg-slate-50 px-4 py-3 text-right">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Extracted
            </p>
            <p className="mt-1 text-2xl font-bold text-cyan-800">
              {requirementCount}
            </p>
          </div>
        </div>
      </div>

      {documents.length > 0 ? (
        <RequirementTable documents={documents} />
      ) : (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-10 text-center text-slate-500">
          Upload documents to populate extracted requirements.
        </div>
      )}
    </section>
  );
}

export default ExtractionStep;
