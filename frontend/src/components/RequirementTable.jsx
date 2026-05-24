function RequirementTable({ documents }) {
  return (
    <div className="space-y-4">
      {documents.map((document) => {
        const requirements = document.requirements || [];
        const documentType = document.documentType || document.expectedType || "DOC";

        return (
          <section
            key={document.id || document.filename}
            className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm"
          >
            <div className="flex flex-col gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-950">
                  {documentType} Extraction
                </h3>
                <p className="mt-1 max-w-3xl truncate text-xs text-slate-500">
                  {document.filename}
                </p>
              </div>
              <div className="text-sm font-semibold text-cyan-800">
                {requirements.length} requirement{requirements.length === 1 ? "" : "s"}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200">
                <thead className="bg-white">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Req ID</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Section</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Requirement Statement</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {requirements.length > 0 ? (
                    requirements.map((requirement, index) => (
                      <tr
                        key={`${document.id || document.filename}-${requirement.req_id || requirement.id || index}`}
                        className="hover:bg-slate-50"
                      >
                        <td className="whitespace-nowrap px-4 py-3 text-sm font-semibold text-cyan-800">
                          {requirement.req_id || requirement.id}
                        </td>
                        <td className="max-w-60 truncate px-4 py-3 text-sm text-slate-500">
                          {requirement.section || requirement.source || document.filename}
                        </td>
                        <td className="px-4 py-3 text-sm text-slate-700">
                          {requirement.text}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td className="px-4 py-4 text-sm font-semibold text-cyan-800">
                        {documentType}-001
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-500">
                        {document.filename}
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-500">
                        No requirements detected by the current extraction pass.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </div>
  );
}

export default RequirementTable;
