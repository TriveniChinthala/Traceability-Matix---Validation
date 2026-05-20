import { useState } from "react";
import { generateRtm } from "../services/api";

function MatrixGenerationStep({ requiredDocs, uploadedDocs }) {
  const uploadedCount = Object.keys(uploadedDocs).length;
  const isReady = uploadedCount === requiredDocs.length;
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationStatus, setGenerationStatus] = useState("");
  const [generationError, setGenerationError] = useState("");

  async function handleGenerateRtm() {
    setIsGenerating(true);
    setGenerationStatus("");
    setGenerationError("");

    try {
      const blob = await generateRtm();
      const downloadUrl = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = downloadUrl;
      anchor.download = "traceability_matrix.xlsx";
      anchor.click();
      window.URL.revokeObjectURL(downloadUrl);
      setGenerationStatus("RTM generated successfully. Excel download started.");
    } catch (error) {
      console.error(error);
      const detail = error?.response?.data?.detail;
      const message =
        typeof detail === "string"
          ? detail
          : detail?.message ||
            "RTM generation failed. Confirm the FastAPI backend is available.";
      setGenerationError(message);
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <section className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-950">Generate RTM</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Finalize the Requirements Traceability Matrix after document upload,
          categorization, extraction, mapping, and gap review are complete.
        </p>

        <button
          type="button"
          onClick={handleGenerateRtm}
          disabled={!isReady || isGenerating}
          className="mt-6 rounded-md bg-cyan-700 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-cyan-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {isGenerating ? "Generating RTM..." : "Generate RTM"}
        </button>

        {generationStatus && (
          <div className="mt-5 rounded-md border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-700">
            {generationStatus}
          </div>
        )}
        {generationError && (
          <div className="mt-5 rounded-md border border-rose-200 bg-rose-50 p-4 text-sm font-medium text-rose-700">
            {generationError}
          </div>
        )}
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h3 className="text-lg font-semibold text-slate-950">RTM Readiness</h3>
        <dl className="mt-5 grid gap-4 sm:grid-cols-2">
          <div className="rounded-md bg-slate-50 p-4">
            <dt className="text-sm font-medium text-slate-500">Document coverage</dt>
            <dd className="mt-2 text-2xl font-bold text-slate-950">
              {uploadedCount}/{requiredDocs.length}
            </dd>
          </div>
          <div className="rounded-md bg-slate-50 p-4">
            <dt className="text-sm font-medium text-slate-500">Approval state</dt>
            <dd className={`mt-2 text-2xl font-bold ${isReady ? "text-emerald-600" : "text-amber-600"}`}>
              {isReady ? "Ready" : "Pending"}
            </dd>
          </div>
        </dl>
      </div>
    </section>
  );
}

export default MatrixGenerationStep;
