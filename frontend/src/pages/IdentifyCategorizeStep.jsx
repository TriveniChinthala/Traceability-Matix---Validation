function IdentifyCategorizeStep({
  requiredDocs,
  uploadedDocs,
  uploadedFiles,
  onRemoveDocument,
}) {
  const detectedLifecycleCount = Object.keys(uploadedDocs).length;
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
                  <td colSpan="5" className="px-4 py-8 text-center text-sm text-slate-500">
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
                      {document.documentType || "Not detected"}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          document.documentType
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-700"
                        }`}
                      >
                        {document.documentType ? "Categorized" : "Needs review"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-500">
                      {document.detectionBasis || "Pending analysis"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {!document.documentType ? (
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
