function TraceTable({ title, traces, documentTypes, rootType }) {
  return (
    <div className="space-y-3">
      <div>
        <h3 className="text-base font-semibold text-slate-950">{title}</h3>
      </div>
      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200">
          <thead className="bg-slate-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                Root
              </th>
              {documentTypes.map((docType) => (
                <th
                  key={docType}
                  className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500"
                >
                  {docType}
                </th>
              ))}
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                Status
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {traces.map((trace, index) => {
              const missingTypes = documentTypes.filter((docType) => !trace[docType]);
              const isComplete = missingTypes.length === 0;
              const root = trace[rootType];

              return (
                <tr
                  key={`${root?.req_id || rootType}-${index}`}
                  className="align-top hover:bg-slate-50"
                >
                  <td className="px-4 py-3 text-sm font-semibold text-slate-900">
                    {root?.req_id || "-"}
                  </td>
                  {documentTypes.map((docType) => {
                    const requirement = trace[docType];

                    return (
                      <td key={docType} className="max-w-xs px-4 py-3 text-sm text-slate-700">
                        {requirement ? (
                          <>
                            <span className="font-semibold text-cyan-800">
                              {requirement.req_id}
                            </span>
                            <span className="ml-2">{requirement.text}</span>
                          </>
                        ) : (
                          <span className="font-semibold text-amber-700">Missing</span>
                        )}
                      </td>
                    );
                  })}
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${
                        isComplete
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-amber-50 text-amber-700"
                      }`}
                    >
                      {isComplete ? "Complete" : `Missing ${missingTypes.join(", ")}`}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default TraceTable;
