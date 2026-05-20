import { useEffect, useRef, useState } from "react";
import { getDocumentPreviewData, getDocumentPreviewUrl } from "../services/api";

function buildPreviewHighlights(blocks) {
  const highlights = [];

  for (const block of blocks) {
    if (block.text) {
      const sentences = block.text
        .split(/(?<=[.!?])\s+/)
        .map((sentence) => sentence.trim())
        .filter(Boolean);

      for (const sentence of sentences) {
        const lowerSentence = sentence.toLowerCase();
        const isUseful =
          sentence.length > 45 &&
          !lowerSentence.includes("prepared by") &&
          !lowerSentence.includes("reviewed by") &&
          !lowerSentence.includes("approved by");

        if (isUseful) {
          highlights.push(sentence);
        }
      }
    }

    if (block.rows) {
      for (const row of block.rows) {
        const cells = row.map((cell) => String(cell || "").trim()).filter(Boolean);
        const rowText = cells.join(" - ");
        if (/\b(URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d+/i.test(rowText)) {
          highlights.push(rowText);
        }
      }
    }

    if (highlights.length >= 5) break;
  }

  return highlights.slice(0, 5);
}

function DocumentContentPreview({ document, previewUrl, canRenderInline }) {
  const [previewData, setPreviewData] = useState(null);
  const [previewError, setPreviewError] = useState("");

  useEffect(() => {
    let isMounted = true;

    if (canRenderInline) {
      setPreviewData(null);
      setPreviewError("");
      return () => {
        isMounted = false;
      };
    }

    async function loadPreviewData() {
      try {
        const result = await getDocumentPreviewData(document.filename);
        if (isMounted) {
          setPreviewData(result);
          setPreviewError("");
        }
      } catch (error) {
        console.error(error);
        if (isMounted) {
          setPreviewError("Preview could not be loaded for this document.");
        }
      }
    }

    if (!canRenderInline) {
      loadPreviewData();
    }

    return () => {
      isMounted = false;
    };
  }, [canRenderInline, document.filename]);

  if (canRenderInline) {
    return (
      <iframe
        title={`Preview ${document.filename}`}
        src={previewUrl}
        className="h-72 w-full bg-white"
      />
    );
  }

  if (previewError) {
    return (
      <div className="flex h-72 items-center justify-center p-6 text-center text-sm text-rose-600">
        {previewError}
      </div>
    );
  }

  if (!previewData) {
    return (
      <div className="flex h-72 items-center justify-center p-6 text-sm text-slate-500">
        Loading preview...
      </div>
    );
  }

  if (!previewData.blocks?.length) {
    return (
      <div className="flex h-72 items-center justify-center p-6 text-center text-sm text-slate-500">
        This document type cannot be previewed inline.
      </div>
    );
  }

  const highlights = buildPreviewHighlights(previewData.blocks);

  return (
    <div className="bg-white px-5 py-5">
      <div className="rounded-md border border-slate-200 bg-slate-50 p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Preview Summary
        </p>
        {highlights.length ? (
          <ul className="mt-3 space-y-2">
            {highlights.map((highlight, index) => (
              <li
                key={`${document.filename}-highlight-${index}`}
                className="text-sm leading-6 text-slate-700"
              >
                {highlight.length > 220 ? `${highlight.slice(0, 220)}...` : highlight}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm leading-6 text-slate-700">
            Preview content was extracted, but no concise summary points were found.
          </p>
        )}
      </div>
    </div>
  );
}

function DocumentPreviewCard({ document }) {
  const previewUrl = getDocumentPreviewUrl(document.filename);
  const fileExtension = document.filename.split(".").pop()?.toLowerCase() || "";
  const canRenderInline = ["pdf", "png", "jpg", "jpeg", "gif", "webp"].includes(
    fileExtension,
  );
  return (
    <article className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 p-4 pb-0">
          <p className="truncate text-lg font-bold text-slate-950">
            {document.filename}
          </p>
          <p className="mt-1 text-xs font-medium uppercase tracking-wide text-slate-500">
            {document.documentType || "Type pending"}
          </p>
        </div>
        <span className="mx-4 mt-4 w-fit rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600 sm:ml-0">
          {fileExtension || "file"}
        </span>
      </div>

      <div className="mx-4 mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
        <span className="rounded-full bg-cyan-100 px-3 py-1 text-xs font-semibold text-cyan-700">
          {document.documentType || "Unknown"}
        </span>
        <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-700">
          Extracted
        </span>
      </div>

      <div className="mt-4 border-t border-slate-100 bg-slate-50">
        <DocumentContentPreview
          document={document}
          previewUrl={previewUrl}
          canRenderInline={canRenderInline}
        />
      </div>
    </article>
  );
}

function UploadStep({
  uploadedFiles,
  uploadingFiles,
  uploadError,
  isRestoringUploads,
  onUploadFiles,
  onRemoveDocument,
  onRemoveAllDocuments,
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const uploadedDocumentCount = uploadedFiles.length;

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    onUploadFiles(event.dataTransfer.files);
  }

  return (
    <section className="space-y-6">
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-sm font-medium text-slate-500">
            {isRestoringUploads ? "Restoring Documents" : "Documents Uploaded"}
          </p>
          <p className="mt-2 text-3xl font-bold text-slate-950">
            {uploadedDocumentCount}
          </p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-sm font-medium text-slate-500">Queued Uploads</p>
          <p className="mt-2 text-3xl font-bold text-cyan-800">
            {uploadingFiles.length}
          </p>
        </div>
      </div>

      <div
        onDragEnter={(event) => {
          event.preventDefault();
          setIsDragging(true);
        }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`rounded-lg border-2 border-dashed bg-white p-8 shadow-sm transition ${
          isDragging
            ? "border-cyan-500 bg-cyan-50"
            : "border-slate-300 hover:border-cyan-300"
        }`}
      >
        <div className="mx-auto max-w-xl text-center">
          <p className="text-lg font-semibold text-slate-950">
            Drop validation lifecycle documents here
          </p>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            Upload URS, FRS, DS, IQ, OQ, and PQ files together. The system
            will identify document categories from filenames in the next step.
          </p>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,.doc,.docx,.txt,.xls,.xlsx"
            onChange={(event) => onUploadFiles(event.target.files)}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            className="mt-5 rounded-md bg-cyan-700 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-cyan-800"
          >
            Select Files
          </button>
        </div>
      </div>

      {uploadError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm font-medium text-rose-700">
          {uploadError}
        </div>
      )}

      <div className="rounded-lg border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col gap-3 border-b border-slate-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-lg font-semibold text-slate-950">Uploaded Files</h2>
          <button
            type="button"
            onClick={onRemoveAllDocuments}
            disabled={uploadedFiles.length === 0 && uploadingFiles.length === 0}
            className="w-fit rounded-md border border-rose-200 bg-white px-4 py-2 text-sm font-semibold text-rose-600 transition hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Remove All
          </button>
        </div>
        <div className="divide-y divide-slate-100">
          {isRestoringUploads ? (
            <p className="px-5 py-8 text-sm text-slate-500">
              Restoring uploaded documents...
            </p>
          ) : uploadedFiles.length === 0 && uploadingFiles.length === 0 ? (
            <p className="px-5 py-8 text-sm text-slate-500">
              No documents uploaded yet.
            </p>
          ) : (
            <>
              {uploadingFiles.map((filename) => (
                <div
                  key={`uploading-${filename}`}
                  className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <p className="truncate font-medium text-slate-900">{filename}</p>
                  <span className="w-fit rounded-full bg-cyan-50 px-3 py-1 text-xs font-semibold text-cyan-700">
                    Uploading
                  </span>
                </div>
              ))}
              {uploadedFiles.map((document) => (
                <div
                  key={document.id}
                  className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <p className="truncate font-medium text-slate-900">
                    {document.filename}
                  </p>
                  <div className="flex items-center gap-3">
                    <span className="w-fit rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                      {document.status}
                    </span>
                    <button
                      type="button"
                      onClick={() => onRemoveDocument(document.id)}
                      className="flex h-8 w-8 items-center justify-center rounded-full border border-rose-200 bg-white text-sm font-bold text-rose-600 transition hover:bg-rose-50 hover:text-rose-700"
                      aria-label={`Remove ${document.filename}`}
                      title="Remove document"
                    >
                      X
                    </button>
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-semibold text-slate-950">
            Document Preview
          </h2>
          <p className="text-sm leading-6 text-slate-600">
            Simple previews of the exact files uploaded in this session.
          </p>
        </div>

        {isRestoringUploads ? (
          <p className="mt-5 rounded-md bg-slate-50 p-4 text-sm text-slate-500">
            Restoring previews...
          </p>
        ) : uploadedFiles.length === 0 ? (
          <p className="mt-5 rounded-md bg-slate-50 p-4 text-sm text-slate-500">
            Upload documents to see simple previews here.
          </p>
        ) : (
          <div className="mt-5 grid gap-4">
            {uploadedFiles.map((document) => (
              <DocumentPreviewCard key={document.id} document={document} />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

export default UploadStep;
