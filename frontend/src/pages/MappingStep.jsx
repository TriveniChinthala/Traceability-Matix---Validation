import { useEffect, useState } from "react";
import MappingTable from "../components/MappingTable";
import { getMappingResults } from "../services/api";

function groupMappingsByCategory(mappings) {
  return (mappings || []).reduce((groups, mapping) => {
    const category = mapping.category || "uncategorized";
    if (!groups[category]) {
      groups[category] = {
        category,
        label: mapping.category_label || "Uncategorized",
        mappings: [],
      };
    }
    groups[category].mappings.push(mapping);
    return groups;
  }, {});
}

function MappingStep({ onMappingReady }) {
  const [mappingResults, setMappingResults] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let isMounted = true;

    async function loadMappings() {
      try {
        const result = await getMappingResults();
        if (isMounted) {
          setMappingResults(result);
          onMappingReady?.(Boolean(result?.mappings));
        }
      } catch (mappingError) {
        console.error(mappingError);
        if (isMounted) {
          const detail = mappingError?.response?.data?.detail;
          const message =
            typeof detail === "string"
              ? detail
              : detail?.message ||
                "Semantic mapping could not be generated from the current uploads.";
          setError(message);
          onMappingReady?.(false);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadMappings();

    return () => {
      isMounted = false;
    };
  }, [onMappingReady]);
  const categoryGroups = Object.values(
    groupMappingsByCategory(mappingResults?.mappings),
  ).sort((firstGroup, secondGroup) => firstGroup.label.localeCompare(secondGroup.label));

  return (
    <section className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-950">Semantic Mapping</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Requirement-level links are generated across the validation lifecycle
          with semantic similarity scoring.
        </p>
      </div>

      {isLoading && (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-sm text-slate-500 shadow-sm">
          Generating requirement-level mappings...
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm font-medium text-rose-700">
          {error}
        </div>
      )}

      {mappingResults && (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-sm font-medium text-slate-500">Mapped Pairs</p>
              <p className="mt-2 text-3xl font-bold text-slate-950">
                {mappingResults.mappings.length}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-sm font-medium text-slate-500">Review Items</p>
              <p className="mt-2 text-3xl font-bold text-slate-950">
                {mappingResults.gaps?.low_confidence_mappings?.length || 0}
              </p>
            </div>
          </div>

          <div className="space-y-3">
            <div>
              <h3 className="text-base font-semibold text-slate-950">
                Lifecycle Semantic Mappings By Category
              </h3>
            </div>
            <div className="space-y-5">
              {categoryGroups.map((group) => (
                <section key={group.category} className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-semibold text-slate-950">
                      {group.label}
                    </h4>
                    <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
                      {group.mappings.length} mapped pairs
                    </span>
                  </div>
                  <MappingTable mappings={group.mappings} hideCategory />
                </section>
              ))}
            </div>
          </div>
        </>
      )}
    </section>
  );
}

export default MappingStep;
