function RequirementTable({ documents }) {
  const rows = documents.flatMap((document) => {
    if (document.requirements?.length > 0) {
      return document.requirements.map((requirement, index) => ({
        rowKey: `${document.id || document.filename}-${requirement.req_id || requirement.id || index}`,
        id: requirement.req_id || requirement.id,
        type: requirement.document_type || requirement.doc_type || document.documentType || document.expectedType,
        source: requirement.source || requirement.source_id || requirement.section || document.filename,
        statement: requirement.text,
      }));
    }

    return [
      {
        rowKey: `${document.id || document.filename}-empty`,
        id: `${document.documentType || document.expectedType || "DOC"}-001`,
        type: document.documentType || document.expectedType,
        source: document.filename,
        statement:
          document.requirementsFound === 0
            ? "No requirements detected by the current extraction pass."
            : "Requirement extraction has not returned data for this document yet.",
      },
    ];
  });

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200">
        <thead className="bg-slate-50">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Req ID</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Document</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Source</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Requirement Statement</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((row) => (
            <tr key={row.rowKey} className="hover:bg-slate-50">
              <td className="whitespace-nowrap px-4 py-3 text-sm font-semibold text-cyan-800">{row.id}</td>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-slate-700">{row.type}</td>
              <td className="max-w-52 truncate px-4 py-3 text-sm text-slate-500">{row.source}</td>
              <td className="px-4 py-3 text-sm text-slate-700">{row.statement}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default RequirementTable;
