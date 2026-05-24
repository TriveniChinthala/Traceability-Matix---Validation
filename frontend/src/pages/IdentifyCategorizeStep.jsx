function formatDetectionBasis(value) {
  if (!value || value === "detected") {
    return [];
  }

  return value
    .split(",")
    .map((basis) => basis.trim())
    .filter(Boolean)
    .map((basis) => basis.charAt(0).toUpperCase() + basis.slice(1));
}

const validationDocumentTypes = new Set(["URS", "FRS", "DS", "IQ", "OQ", "PQ"]);

function canRemoveDocument(document) {
  return !validationDocumentTypes.has(String(document.documentType || "").toUpperCase());
}

function IdentifyCategorizeStep({
  requiredDocs,
  referenceDocs,
  uploadedDocs,
  uploadedFiles,
  conceptReview,
  validationPackages,
  formatConceptName,
  onRemoveDocument,
}) {
  const detectedLifecycleCount = requiredDocs.filter(
    (docType) => uploadedDocs[docType],
  ).length;
  const missingDocs = requiredDocs.filter((docType) => !uploadedDocs[docType]);
  const uncategorizedCount = uploadedFiles.filter(
    (document) => !document.documentType,
  ).length;

  return (
    <section className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-950">
          Identify & Categorize Documents
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Uploaded documents are identified from their content, title, and
          internal structure, then categorized into the validation lifecycle set.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-sm font-medium text-slate-500">Lifecycle Types Detected</p>
          <p className="mt-2 text-3xl font-bold text-slate-950">
            {detectedLifecycleCount}/{requiredDocs.length}
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-sm font-medium text-slate-500">Lifecycle Types Missing</p>
          <p className="mt-2 text-3xl font-bold text-rose-600">
            {missingDocs.length}
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-sm font-medium text-slate-500">Needs Review</p>
          <p className="mt-2 text-3xl font-bold text-amber-600">
            {uncategorizedCount}
          </p>
        </div>
      </div>

      {conceptReview?.knownConcepts?.length > 0 && (
        <div className="grid gap-3 md:grid-cols-2">
          {conceptReview.knownConcepts.map((concept) => (
            <div
              key={concept}
              className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
            >
              <h3 className="text-sm font-semibold text-slate-950">
                {conceptReview.groups[concept][0]?.categoryLabel || formatConceptName(concept)}
              </h3>
              {validationPackages?.find((item) => item.category === concept) && (
                <div className="mt-1 space-y-1 text-xs font-medium text-slate-500">
                  <p>
                    {
                      validationPackages.find((item) => item.category === concept)
                        .missingDocs.length
                    } missing lifecycle document
                  </p>
                  {validationPackages.find((item) => item.category === concept)
                    .hasDuplicateTypes && (
                    <p className="text-rose-600">
                      Duplicate lifecycle types detected
                    </p>
                  )}
                </div>
              )}
              <ul className="mt-3 space-y-2">
                {conceptReview.groups[concept].map((document) => (
                  <li
                    key={document.id}
                    className="flex items-center justify-between gap-3 text-sm text-slate-700"
                  >
                    <span>{document.filename}</span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">
                      {document.isReference ? "Reference" : document.documentType}
                    </span>
                    {canRemoveDocument(document) ? (
                      <button
                        type="button"
                        onClick={() => onRemoveDocument(document.id)}
                        className="rounded-md border border-rose-200 bg-white px-3 py-1.5 text-xs font-semibold text-rose-600 transition hover:bg-rose-50"
                      >
                        Remove
                      </button>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200">
            <thead className="bg-slate-50">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Filename
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Detected Type
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Category
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Categorized Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Detection Basis
                </th>
                <th className="px-4 py-3 text-right text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {uploadedFiles.length === 0 ? (
                <tr>
                  <td colSpan="6" className="px-4 py-8 text-center text-sm text-slate-500">
                    Upload documents to begin categorization.
                  </td>
                </tr>
              ) : (
                uploadedFiles.map((document) => (
                  <tr key={document.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 text-sm font-medium text-slate-900">
                      {document.filename}
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-700">
                      {document.isReference
                        ? "Reference"
                        : document.documentType || "Not detected"}
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-700">
                      {document.categoryLabel || formatConceptName(document.category)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          document.documentType
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-700"
                        }`}
                      >
                        {document.isReference
                          ? `${referenceDocs?.[0] || "SOP"} reference`
                          : document.documentType
                            ? "Categorized"
                            : "Needs review"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-500">
                      {formatDetectionBasis(document.detectionBasis).length ? (
                        <div className="flex flex-wrap gap-2">
                          {formatDetectionBasis(document.detectionBasis).map((basis) => (
                            <span
                              key={`${document.id}-${basis}`}
                              className="rounded-full bg-cyan-50 px-2.5 py-1 text-xs font-semibold text-cyan-700"
                            >
                              {basis}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-amber-700">
                          {document.documentType ? "Detected, basis unavailable" : "Pending analysis"}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {canRemoveDocument(document) ? (
                        <button
                          type="button"
                          onClick={() => onRemoveDocument(document.id)}
                          className="rounded-md border border-rose-200 bg-white px-3 py-1.5 text-xs font-semibold text-rose-600 transition hover:bg-rose-50"
                        >
                          Delete
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">-</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

export default IdentifyCategorizeStep;
