function Stepper({ steps, currentStep, onStepSelect, canAccessStep, getStepStatus }) {
  return (
    <nav aria-label="Workflow progress" className="overflow-x-auto rounded-lg border border-slate-200 bg-white p-3 shadow-sm">
      <ol className="flex min-w-max items-center gap-2">
        {steps.map((step, index) => {
          const isActive = index === currentStep;
          const isAccessible = canAccessStep(index);
          const stepStatus = getStepStatus?.(index) || "pending";
          const isComplete = stepStatus === "complete";
          const isWarning = stepStatus === "warning";

          return (
            <li key={step} className="flex items-center">
              <button
                type="button"
                onClick={() => onStepSelect(index)}
                disabled={!isAccessible}
                className={`flex items-center gap-3 rounded-md px-3 py-2 text-left transition ${
                  isActive
                    ? "bg-cyan-700 text-white shadow-sm"
                    : isComplete
                      ? "bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                      : isWarning
                        ? "bg-amber-50 text-amber-800 hover:bg-amber-100"
                      : "text-slate-500 hover:bg-slate-50 hover:text-slate-900"
                } disabled:cursor-not-allowed disabled:opacity-45`}
              >
                <span
                  className={`flex h-8 w-8 items-center justify-center rounded-full text-sm font-bold ${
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
                <span className="max-w-36 text-sm font-semibold leading-tight">
                  {step}
                </span>
              </button>
              {index < steps.length - 1 && (
                <span className="mx-2 h-px w-8 bg-slate-200" aria-hidden="true" />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export default Stepper;
