function WorkflowSidebar({ steps, currentStep, onStepSelect, canAccessStep, getStepStatus }) {
  return (
    <aside className="rounded-lg border border-slate-200 bg-white p-3 shadow-sm">
      <nav aria-label="Workflow steps">
        <ol className="space-y-2">
          {steps.map((step, index) => {
            const isActive = index === currentStep;
            const isAccessible = canAccessStep(index);
            const stepStatus = getStepStatus?.(index) || "pending";
            const isComplete = stepStatus === "complete";
            const isWarning = stepStatus === "warning";

            return (
              <li key={step}>
                <button
                  type="button"
                  onClick={() => onStepSelect(index)}
                  disabled={!isAccessible}
                  className={`flex w-full items-center gap-3 rounded-md px-3 py-3 text-left transition ${
                    isActive
                      ? "bg-cyan-700 text-white shadow-sm"
                      : isComplete
                        ? "bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                        : isWarning
                          ? "bg-amber-50 text-amber-800 hover:bg-amber-100"
                        : "text-slate-600 hover:bg-slate-50 hover:text-slate-950"
                  } disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:bg-transparent disabled:hover:text-slate-600`}
                >
                  <span
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold ${
                      isActive
                        ? "bg-white text-cyan-700"
                        : isComplete
                          ? "bg-emerald-600 text-white"
                          : isWarning
                            ? "bg-amber-500 text-white"
                          : "bg-slate-100 text-slate-500"
                    }`}
                  >
                    {isComplete ? "OK" : isWarning ? "!" : index + 1}
                  </span>
                  <span className="text-sm font-semibold leading-tight">{step}</span>
                </button>
              </li>
            );
          })}
        </ol>
      </nav>
    </aside>
  );
}

export default WorkflowSidebar;
