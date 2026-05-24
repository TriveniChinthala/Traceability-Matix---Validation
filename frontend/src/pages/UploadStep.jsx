import { useEffect, useRef, useState } from "react";
import { getDocumentPreviewData } from "../services/api";

function canRemoveUploadedDocument(document) {
  return Boolean(document?.filename);
}

function previewBlockToText(block) {
  if (block.type === "image") {
    return "";
  }

  if (block.text) {
    return block.text;
  }

  if (block.rows) {
    return block.rows
      .map((row) => row.map((cell) => String(cell || "").trim()).join("    "))
      .join("\n");
  }

  return "";
}

function buildExtractedPreviewText(blocks) {
  return blocks
    .map(previewBlockToText)
    .filter(Boolean)
    .join("\n")
    .slice(0, 6000);
}

function isHeadingText(text) {
  return /^(\d+(\.\d+)*\.?\s+)?[A-Z][A-Za-z0-9 &/()-]{2,}$/.test(text || "");
}

function renderHighlightedText(text) {
  const parts = String(text || "").split(/((?:URS|FRS|DS|IQ|OQ|PQ)-\d+)/gi);

  return parts.map((part, index) => {
    if (/^(?:URS|FRS|DS|IQ|OQ|PQ)-\d+$/i.test(part)) {
      return (
        <span
          key={`${part}-${index}`}
          className="rounded bg-cyan-50 px-1.5 py-0.5 font-semibold text-cyan-800"
        >
          {part.toUpperCase()}
        </span>
      );
    }

    return <span key={`${part}-${index}`}>{part}</span>;
  });
}

function PreviewParagraph({ text }) {
  const lines = String(text || "")
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean);

  return (
    <div className="space-y-2">
      {lines.map((line, index) => {
        if (isHeadingText(line)) {
          return (
            <h4 key={`${line}-${index}`} className="text-sm font-bold text-slate-950">
              {renderHighlightedText(line)}
            </h4>
          );
        }

        return (
          <p key={`${line}-${index}`} className="text-sm leading-6 text-slate-700">
            {renderHighlightedText(line)}
          </p>
        );
      })}
    </div>
  );
}

function PreviewTable({ rows }) {
  const previewRows = rows.slice(0, 12);

  return (
    <div className="overflow-x-auto rounded-md border border-slate-200">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <tbody className="divide-y divide-slate-100">
          {previewRows.map((row, rowIndex) => (
            <tr
              key={`${row.join("-")}-${rowIndex}`}
              className={rowIndex === 0 ? "bg-slate-50" : "bg-white"}
            >
              {row.map((cell, cellIndex) => (
                <td
                  key={`${cell}-${cellIndex}`}
                  className={`px-3 py-2 align-top leading-6 ${
                    rowIndex === 0
                      ? "font-semibold text-slate-800"
                      : cellIndex === 0
                        ? "font-semibold text-cyan-800"
                        : "text-slate-700"
                  }`}
                >
                  {renderHighlightedText(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PreviewOverview({ block }) {
  return (
    <section className="rounded-md border border-slate-200 bg-white p-4">
      <h4 className="text-sm font-semibold text-slate-950">{block.title}</h4>
      <ul className="mt-3 space-y-2">
        {(block.items || []).map((item, index) => (
          <li key={`${block.title}-${index}`} className="text-sm leading-6 text-slate-700">
            {typeof item === "string" ? (
              renderHighlightedText(item)
            ) : (
              <>
                <span className="font-semibold text-cyan-800">{item.id}</span>
                <span className="ml-2">{renderHighlightedText(item.text)}</span>
                {item.section ? (
                  <span className="ml-2 text-xs font-medium text-slate-500">
                    {item.section}
                  </span>
                ) : null}
              </>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function PreviewImage({ block }) {
  return (
    <figure className="overflow-hidden rounded-md border border-slate-200 bg-white">
      <img
        src={block.src}
        alt={block.title || "Document page preview"}
        className="max-h-96 w-full object-contain"
      />
      {block.title && (
        <figcaption className="border-t border-slate-100 px-3 py-2 text-xs font-medium text-slate-500">
          {block.title}
        </figcaption>
      )}
    </figure>
  );
}

function StructuredPreview({ blocks }) {
  return (
    <div className="max-h-96 space-y-4 overflow-auto rounded-md bg-slate-50 p-4">
      {blocks.slice(0, 10).map((block, index) => {
        if (block.type === "overview" || block.type === "requirements_summary") {
          return <PreviewOverview key={`${block.type}-${index}`} block={block} />;
        }

        if (block.type === "image" && block.src) {
          return <PreviewImage key={`image-${index}`} block={block} />;
        }

        if (block.type === "heading") {
          return (
            <div
              key={`heading-${index}`}
              className="border-b border-slate-200 pb-2 text-sm font-bold text-slate-950"
            >
              {renderHighlightedText(block.text)}
            </div>
          );
        }

        if (block.type === "requirement") {
          return (
            <div
              key={`requirement-${index}`}
              className="rounded-md border border-cyan-100 bg-white p-3"
            >
              {block.title && (
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {block.title}
                </p>
              )}
              <p className="text-sm leading-6 text-slate-700">
                {renderHighlightedText(block.text)}
              </p>
            </div>
          );
        }

        if (block.rows) {
          return <PreviewTable key={`table-${index}`} rows={block.rows} />;
        }

        return (
          <div key={`paragraph-${index}`} className="space-y-2">
            {block.title && (
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {block.title}
              </p>
            )}
            <PreviewParagraph text={block.text} />
          </div>
        );
      })}
    </div>
  );
}

function DocumentContentPreview({ document }) {
  const [previewData, setPreviewData] = useState(null);
  const [previewError, setPreviewError] = useState("");

  useEffect(() => {
    let isMounted = true;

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

    loadPreviewData();

    return () => {
      isMounted = false;
    };
  }, [document.filename]);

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

  const extractedText = buildExtractedPreviewText(previewData.blocks);

  return (
    <details open className="border-t border-slate-100 bg-white">
      <summary className="cursor-pointer select-none border-b border-slate-200 bg-slate-50 px-5 py-3 text-sm font-medium text-slate-800">
        Document preview
      </summary>
      <div className="px-5 py-5">
        <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <h3 className="text-sm font-semibold text-slate-950">{document.filename}</h3>
          {previewData.page_count && (
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
              {previewData.page_count} page{previewData.page_count === 1 ? "" : "s"}
            </span>
          )}
        </div>
        {previewData.blocks.length || extractedText ? (
          <StructuredPreview blocks={previewData.blocks} />
        ) : (
          <div className="mt-4 rounded-md bg-slate-50 p-4 text-sm text-slate-500">
            No extracted content was available for preview.
          </div>
        )}
      </div>
    </details>
  );
}

function DocumentPreviewCard({ document }) {
  const fileExtension = document.filename.split(".").pop()?.toLowerCase() || "";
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

      <div className="mt-4 bg-slate-50">
        <DocumentContentPreview document={document} />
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
                      disabled={!canRemoveUploadedDocument(document)}
                      className="flex h-8 w-8 items-center justify-center rounded-full border border-rose-200 bg-white text-sm font-bold text-rose-600 transition hover:bg-rose-50 hover:text-rose-700 disabled:cursor-not-allowed disabled:opacity-50"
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
