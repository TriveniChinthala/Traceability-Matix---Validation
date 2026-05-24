import { useRef } from "react";
import GapAlert from "../components/GapAlert";

function MissingDocumentRow({ docType, uploadingFiles, onUploadFiles }) {
  const inputRef = useRef(null);
  const isUploading = uploadingFiles.some((filename) =>
    filename.toUpperCase().includes(docType),
  );

  return (
    <div className="rounded-lg border border-rose-200 bg-white p-4 shadow-sm">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="font-semibold text-slate-950">{docType} is missing</h3>
          <p className="mt-1 text-sm leading-6 text-slate-600">
            Upload the missing lifecycle artifact here to recheck coverage immediately.
          </p>
        </div>
        <div>
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.doc,.docx,.txt,.xls,.xlsx"
            onChange={(event) => onUploadFiles(event.target.files, docType)}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={isUploading}
            className="rounded-md bg-cyan-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-cyan-800 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            {isUploading ? "Uploading..." : `Upload ${docType}`}
          </button>
        </div>
      </div>
    </div>
  );
}

function MissingDocsStep({
  requiredDocs,
  uploadedDocs,
  uploadingFiles,
  uploadError,
  onUploadFiles,
  validationPackages,
}) {
  const missingDocs = requiredDocs.filter((docType) => !uploadedDocs[docType]);
  const incompletePackages = (validationPackages || []).filter(
    (validationPackage) =>
      validationPackage.missingDocs.length > 0 || validationPackage.hasDuplicateTypes,
  );
  const displayedMissingDocs =
    incompletePackages.length > 0
      ? [...new Set(incompletePackages.flatMap((item) => item.missingDocs))]
      : missingDocs;

  return (
    <section className="space-y-6">
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-950">
          Missing Document Detection
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Resolve missing validation artifacts directly in this workflow step
          before mapping proceeds.
        </p>
      </div>

      {uploadError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm font-medium text-rose-700">
          {uploadError}
        </div>
      )}

      {displayedMissingDocs.length === 0 && incompletePackages.length === 0 ? (
        <GapAlert
          severity="success"
          title="All required documents are available"
          description="Every detected validation package contains the expected URS, FRS, DS, IQ, OQ, and PQ artifacts."
        />
      ) : (
        <div className="space-y-4">
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm font-medium text-amber-800">
            Next step is locked until each validation category has a complete lifecycle set.
          </div>
          {incompletePackages.length > 0 && (
            <div className="grid gap-3 md:grid-cols-2">
              {incompletePackages.map((validationPackage) => (
                <div
                  key={validationPackage.category}
                  className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <h3 className="text-sm font-semibold text-slate-950">
                    {validationPackage.label}
                  </h3>
                  <p className="mt-2 text-sm text-slate-600">
                    Missing:{" "}
                    {validationPackage.missingDocs.length
                      ? validationPackage.missingDocs.join(", ")
                      : "None"}
                  </p>
                  {validationPackage.hasDuplicateTypes && (
                    <div className="mt-3 rounded-md border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
                      Same category has more than one file for:{" "}
                      {Object.keys(validationPackage.duplicateDocs).join(", ")}.
                      Remove the extra document or separate it into the correct category.
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
          {displayedMissingDocs.length > 0 && (
            <div className="grid gap-4">
            {displayedMissingDocs.map((docType) => (
              <MissingDocumentRow
                key={docType}
                docType={docType}
                uploadingFiles={uploadingFiles}
                onUploadFiles={onUploadFiles}
              />
            ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export default MissingDocsStep;
