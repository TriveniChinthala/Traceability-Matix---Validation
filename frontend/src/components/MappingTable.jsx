function MappingTable({ mappings }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200">
        <thead className="bg-slate-50">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Source</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Source Requirement</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Target</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Target Requirement</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Similarity</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Confidence</th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {mappings.map((row) => (
            <tr key={`${row.source_id}-${row.target_id}`} className="hover:bg-slate-50">
              <td className="px-4 py-3 text-sm font-semibold text-slate-900">{row.source_type}</td>
              <td className="px-4 py-3 text-sm text-slate-700">
                <span className="font-semibold text-cyan-800">{row.source_id}</span>
                <span className="ml-2">{row.source_text}</span>
              </td>
              <td className="px-4 py-3 text-sm font-semibold text-slate-900">{row.target_type}</td>
              <td className="px-4 py-3 text-sm text-slate-700">
                <span className="font-semibold text-cyan-800">{row.target_id}</span>
                <span className="ml-2">{row.target_text}</span>
              </td>
              <td className="px-4 py-3 text-sm text-slate-700">{Math.round(row.similarity * 100)}%</td>
              <td className="px-4 py-3 text-sm text-slate-700">{row.confidence}</td>
              <td className="px-4 py-3">
                <span
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    row.status === "Mapped"
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-amber-50 text-amber-700"
                  }`}
                >
                  {row.status}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default MappingTable;
