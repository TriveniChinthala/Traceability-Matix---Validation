import { useCallback, useEffect, useMemo, useState } from "react";
import Stepper from "./components/Stepper";
import WorkflowSidebar from "./components/WorkflowSidebar";
import ExtractionStep from "./pages/ExtractionStep";
import GapAnalysisStep from "./pages/GapAnalysisStep";
import IdentifyCategorizeStep from "./pages/IdentifyCategorizeStep";
import MappingStep from "./pages/MappingStep";
import MatrixGenerationStep from "./pages/MatrixGenerationStep";
import MissingDocsStep from "./pages/MissingDocsStep";
import UploadStep from "./pages/UploadStep";
import {
  deleteAllDocuments,
  deleteDocument,
  getUploadedDocuments,
  uploadDocument,
} from "./services/api";

const requiredDocs = ["URS", "FRS", "DS", "IQ", "OQ", "PQ"];
const referenceDocs = ["SOP"];
const conceptProfiles = {
  fermenter: [
    "fermenter",
    "fermentation",
    "bioreactor",
    "vessel",
    "agitation",
    "agitator",
    "sparger",
    "aeration",
    "broth",
    "media",
    "cip",
    "sip",
  ],
  heart_rate_monitor: [
    "heart",
    "rate",
    "heartrate",
    "bpm",
    "wearable",
    "wellness",
    "biometric",
    "mobile",
    "alert",
    "sensor",
  ],
};

const workflowSteps = [
  "Upload Documents",
  "Identify & Categorize Documents",
  "Missing Document Detection",
  "Requirement Extraction",
  "Semantic Mapping",
  "Gap Analysis",
  "Generate RTM",
];

function normalizeConceptText(value) {
  return String(value || "").toLowerCase().replace(/[^a-z0-9]+/g, " ");
}

function inferDocumentConcept(document) {
  const requirementText = (document.requirements || [])
    .slice(0, 12)
    .map((requirement) => requirement.text)
    .join(" ");
  const text = normalizeConceptText(`${document.filename} ${requirementText}`);
  const scores = Object.fromEntries(
    Object.entries(conceptProfiles).map(([concept, terms]) => [
      concept,
      terms.reduce((score, term) => {
        const normalizedTerm = normalizeConceptText(term).trim();
        return score + (normalizedTerm && text.includes(normalizedTerm) ? 1 : 0);
      }, 0),
    ]),
  );
  const [concept, score] = Object.entries(scores).sort(
    ([, firstScore], [, secondScore]) => secondScore - firstScore,
  )[0];

  return score > 0 ? concept : "unknown";
}

function formatConceptName(concept) {
  if (!concept || concept === "unknown") return "Unknown concept";
  return concept
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function App() {
  const [currentStep, setCurrentStep] = useState(0);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [uploadingFiles, setUploadingFiles] = useState([]);
  const [uploadError, setUploadError] = useState("");
  const [uploadErrorScope, setUploadErrorScope] = useState("");
  const [isRestoringUploads, setIsRestoringUploads] = useState(true);
  const [isMappingReady, setIsMappingReady] = useState(false);

  const toUploadedFile = useCallback((document) => ({
    id: document.id || `${document.filename}-${document.document_type || document.documentType}`,
    filename: document.filename,
    documentType: document.document_type || document.documentType || "",
    detectionBasis: document.detection_basis || document.detectionBasis || "",
    category: document.category || "unknown",
    categoryLabel: document.category_label || document.categoryLabel || "Unknown category",
    isReference: document.is_reference ?? document.isReference ?? false,
    status: document.status || "uploaded successfully",
    requirementsFound: document.requirements_found ?? document.requirementsFound ?? null,
    requirements: document.requirements || [],
    uploadedAt: document.uploaded_at || document.uploadedAt || new Date().toISOString(),
  }), []);

  const getUploadErrorMessage = useCallback((error, fallback) => {
    const detail = error?.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (detail?.message) return detail.message;
    return fallback;
  }, []);

  useEffect(() => {
    let isMounted = true;

    async function restoreUploadedDocuments() {
      try {
        const result = await getUploadedDocuments();
        if (!isMounted) return;
        setUploadedFiles((result.documents || []).map(toUploadedFile));
        setUploadError("");
        setUploadErrorScope("");
      } catch (error) {
        if (!isMounted) return;
        console.error(error);
        setUploadError("Uploaded documents could not be restored. Confirm the FastAPI backend is running.");
        setUploadErrorScope("upload");
      } finally {
        if (isMounted) {
          setIsRestoringUploads(false);
        }
      }
    }

    restoreUploadedDocuments();

    return () => {
      isMounted = false;
    };
  }, [toUploadedFile]);

  const uploadedDocs = useMemo(
    () =>
      uploadedFiles.reduce((documentsByType, document) => {
        if (document.documentType && !documentsByType[document.documentType]) {
          documentsByType[document.documentType] = document;
        }

        return documentsByType;
      }, {}),
    [uploadedFiles],
  );

  const uploadedCount = uploadedFiles.length;
  const needsReviewCount = uploadedFiles.filter((document) => !document.documentType).length;
  const validationPackages = useMemo(() => {
    const groupedPackages = uploadedFiles
      .filter((document) => requiredDocs.includes(document.documentType))
      .reduce((packages, document) => {
        const category = document.category || inferDocumentConcept(document);
        const label =
          document.categoryLabel ||
          (category === "unknown" ? "Unknown category" : formatConceptName(category));

        if (!packages[category]) {
          packages[category] = {
            category,
            label,
            documents: {},
            duplicateDocs: {},
            missingDocs: [],
            hasDuplicateTypes: false,
            isComplete: false,
          };
        }

        if (!packages[category].documents[document.documentType]) {
          packages[category].documents[document.documentType] = [];
        }
        packages[category].documents[document.documentType].push(document);
        return packages;
      }, {});

    return Object.values(groupedPackages)
      .map((validationPackage) => {
        const missing = requiredDocs.filter(
          (docType) => !validationPackage.documents[docType],
        );
        const duplicateDocs = Object.fromEntries(
          Object.entries(validationPackage.documents).filter(
            ([, documents]) => documents.length > 1,
          ),
        );
        const hasDuplicateTypes = Object.keys(duplicateDocs).length > 0;
        return {
          ...validationPackage,
          duplicateDocs,
          hasDuplicateTypes,
          missingDocs: missing,
          isComplete: missing.length === 0 && !hasDuplicateTypes,
        };
      })
      .sort((firstPackage, secondPackage) =>
        firstPackage.label.localeCompare(secondPackage.label),
      );
  }, [uploadedFiles]);
  const missingDocs = [
    ...new Set(validationPackages.flatMap((validationPackage) => validationPackage.missingDocs)),
  ];
  const hasDuplicatePackageTypes = validationPackages.some(
    (validationPackage) => validationPackage.hasDuplicateTypes,
  );
  const conceptReview = useMemo(() => {
    const documentsWithType = uploadedFiles.filter((document) => document.documentType);
    const groups = documentsWithType.reduce((groupedDocuments, document) => {
      const concept = document.category || inferDocumentConcept(document);
      if (!groupedDocuments[concept]) groupedDocuments[concept] = [];
      groupedDocuments[concept].push(document);
      return groupedDocuments;
    }, {});
    const knownConcepts = Object.keys(groups).filter((concept) => concept !== "unknown");

    return {
      groups,
      knownConcepts,
      isMixedConcept: false,
      primaryConcept: knownConcepts[0] || "unknown",
      message: "",
    };
  }, [uploadedFiles]);
  const isFirstStep = currentStep === 0;
  const isLastStep = currentStep === workflowSteps.length - 1;
  const missingDocsStepIndex = 2;
  const isMissingDocsGateBlocked =
    currentStep === missingDocsStepIndex &&
    (missingDocs.length > 0 || hasDuplicatePackageTypes);

  const handleFileUpload = useCallback(async (files, forcedType = "") => {
    const fileList = Array.from(files || []);
    if (fileList.length === 0) return;

    const existingFilenames = new Set(uploadedFiles.map((document) => document.filename));
    const pendingFilenames = new Set(uploadingFiles);
    const duplicateFiles = fileList.filter(
      (file) => existingFilenames.has(file.name) || pendingFilenames.has(file.name),
    );
    if (duplicateFiles.length > 0) {
      const duplicateNames = duplicateFiles.map((file) => file.name).join(", ");
      const message = `This document is already uploaded: ${duplicateNames}`;
      setUploadError(message);
      setUploadErrorScope(forcedType ? "missing-docs" : "upload");
    }

    const newFiles = fileList.filter(
      (file) => !existingFilenames.has(file.name) && !pendingFilenames.has(file.name),
    );
    if (newFiles.length === 0) return;

    const pendingFileNames = newFiles.map((file) => file.name);
    setUploadingFiles((previousFiles) => [...previousFiles, ...pendingFileNames]);
    if (duplicateFiles.length === 0) {
      setUploadError("");
      setUploadErrorScope("");
    }

    const results = await Promise.allSettled(
      newFiles.map(async (file) => {
        const result = await uploadDocument(file, forcedType);
        return toUploadedFile({
          id: `${file.name}-${file.lastModified}-${crypto.randomUUID()}`,
          filename: result.filename || file.name,
          document_type: result.document_type || "",
          detection_basis: result.detection_basis || "",
          category: result.category || "unknown",
          category_label: result.category_label || "Unknown category",
          is_reference: result.is_reference || false,
          status: result.status || "uploaded",
          requirements_found: result.requirements_found ?? null,
          requirements: result.requirements || [],
          uploadedAt: new Date().toISOString(),
        });
      }),
    );

    const successfulFiles = results
      .filter((result) => result.status === "fulfilled")
      .map((result) => result.value);
    const failedCount = results.filter((result) => result.status === "rejected").length;

    if (successfulFiles.length > 0) {
      setUploadedFiles((previousFiles) => [...previousFiles, ...successfulFiles]);
      setIsMappingReady(false);
    }

    if (failedCount > 0) {
      const rejectedReason = results.find((result) => result.status === "rejected")?.reason;
      setUploadError(getUploadErrorMessage(
        rejectedReason,
        `${failedCount} file${failedCount === 1 ? "" : "s"} failed to upload. Confirm the FastAPI backend is running at http://127.0.0.1:8000.`,
      ));
      setUploadErrorScope(forcedType ? "missing-docs" : "upload");
    } else {
      setUploadError("");
      setUploadErrorScope("");
    }

    setUploadingFiles((previousFiles) =>
      previousFiles.filter((filename) => !pendingFileNames.includes(filename)),
    );
  }, [getUploadErrorMessage, toUploadedFile, uploadedFiles, uploadingFiles]);

  const handleRemoveDocument = useCallback(async (documentId) => {
    const documentToRemove = uploadedFiles.find(
      (document) => document.id === documentId,
    );
    if (!documentToRemove) return;

    setUploadError("");
    setUploadErrorScope("");

    try {
      await deleteDocument(documentToRemove.filename);
      setUploadedFiles((previousFiles) =>
        previousFiles.filter((document) => document.id !== documentId),
      );
      setIsMappingReady(false);
    } catch (error) {
      console.error(error);
      if (error?.response?.status === 404) {
        setUploadedFiles((previousFiles) =>
          previousFiles.filter((document) => document.id !== documentId),
        );
        setIsMappingReady(false);
        return;
      }

      setUploadError(getUploadErrorMessage(
        error,
        "Document could not be removed. Confirm the FastAPI backend is running.",
      ));
      setUploadErrorScope("upload");
    }
  }, [getUploadErrorMessage, uploadedFiles]);

  const handleRemoveAllDocuments = useCallback(async () => {
    setUploadError("");
    setUploadErrorScope("");

    try {
      await deleteAllDocuments();
      setUploadedFiles([]);
      setUploadingFiles([]);
      setIsMappingReady(false);
    } catch (error) {
      console.error(error);
      setUploadError(getUploadErrorMessage(
        error,
        "Uploaded documents could not be removed. Confirm the FastAPI backend is running.",
      ));
      setUploadErrorScope("upload");
    }
  }, [getUploadErrorMessage]);

  const activeStep = useMemo(() => {
    const commonProps = {
      requiredDocs,
      uploadedDocs,
      uploadedFiles,
      uploadingFiles,
      uploadError:
        currentStep === missingDocsStepIndex
          ? uploadErrorScope === "missing-docs"
            ? uploadError
            : ""
          : uploadErrorScope === "upload"
            ? uploadError
            : "",
      isRestoringUploads,
      onUploadFiles: handleFileUpload,
      onRemoveDocument: handleRemoveDocument,
      onRemoveAllDocuments: handleRemoveAllDocuments,
    };

    switch (currentStep) {
      case 0:
        return <UploadStep {...commonProps} />;
      case 1:
        return (
          <IdentifyCategorizeStep
            requiredDocs={requiredDocs}
            referenceDocs={referenceDocs}
            uploadedDocs={uploadedDocs}
            uploadedFiles={uploadedFiles}
            conceptReview={conceptReview}
            validationPackages={validationPackages}
            formatConceptName={formatConceptName}
            onRemoveDocument={handleRemoveDocument}
          />
        );
      case 2:
        return <MissingDocsStep {...commonProps} validationPackages={validationPackages} />;
      case 3:
        return <ExtractionStep uploadedFiles={uploadedFiles} />;
      case 4:
        return (
          <MappingStep
            uploadedDocs={uploadedDocs}
            onMappingReady={setIsMappingReady}
          />
        );
      case 5:
        return <GapAnalysisStep {...commonProps} />;
      case 6:
        return <MatrixGenerationStep {...commonProps} />;
      default:
        return null;
    }
  }, [conceptReview, currentStep, uploadError, uploadErrorScope, uploadedDocs, uploadedFiles, uploadingFiles, isRestoringUploads, handleFileUpload, handleRemoveDocument, handleRemoveAllDocuments, validationPackages]);

  function goNext() {
    if (isNextBlocked) return;
    setCurrentStep((step) => Math.min(step + 1, workflowSteps.length - 1));
  }

  function goBack() {
    setCurrentStep((step) => Math.max(step - 1, 0));
  }

  function canAccessStep(stepIndex) {
    if (
      stepIndex > 0 &&
      (isRestoringUploads || uploadingFiles.length > 0 || uploadedCount === 0)
    ) {
      return false;
    }

    if ((missingDocs.length > 0 || hasDuplicatePackageTypes) && stepIndex > missingDocsStepIndex) {
      return false;
    }

    if (stepIndex > 4 && !isMappingReady) {
      return false;
    }

    return true;
  }

  function handleStepSelect(stepIndex) {
    if (canAccessStep(stepIndex)) {
      setCurrentStep(stepIndex);
    }
  }

  function getStepStatus(stepIndex) {
    const hasUploads = uploadedCount > 0;
    const hasAllRequiredDocs =
      hasUploads && missingDocs.length === 0 && !hasDuplicatePackageTypes;
    const hasUnreviewedDocs = needsReviewCount > 0;
    const isPastOrCurrent = stepIndex <= currentStep;

    if (!isPastOrCurrent) {
      return "pending";
    }

    switch (stepIndex) {
      case 0:
        if (isRestoringUploads || uploadingFiles.length > 0) return "pending";
        if (hasAllRequiredDocs) return "complete";
        return hasUploads ? "warning" : "pending";
      case 1:
        if (hasAllRequiredDocs && !hasUnreviewedDocs) return "complete";
        return hasUploads ? "warning" : "pending";
      case 2:
        if (hasAllRequiredDocs) return "complete";
        return hasUploads ? "warning" : "pending";
      case 3:
        if (hasAllRequiredDocs) return "complete";
        return "pending";
      default:
        if (stepIndex === 4 && isMappingReady) return "complete";
        return stepIndex < currentStep ? "complete" : "pending";
    }
  }

  const isUploadStepBlocked =
    currentStep === 0 &&
    (isRestoringUploads || uploadingFiles.length > 0 || uploadedCount === 0);
  const isMappingStepBlocked = currentStep === 4 && !isMappingReady;
  const isConceptStepBlocked = false;
  const isNextBlocked =
    isLastStep ||
    isMissingDocsGateBlocked ||
    isUploadStepBlocked ||
    isConceptStepBlocked ||
    isMappingStepBlocked;
  const nextButtonLabel = isLastStep
    ? ""
    : isUploadStepBlocked
      ? uploadingFiles.length > 0
        ? "Uploading..."
        : "Upload Documents"
      : isMissingDocsGateBlocked
      ? "Upload Missing Documents"
      : isMappingStepBlocked
        ? "Generate Mapping"
      : "Next Step";

  function renderNavigationControls() {
    return (
      <>
        <button
          type="button"
          onClick={goBack}
          disabled={isFirstStep}
          className="rounded-md border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Back
        </button>

        <button
          type="button"
          onClick={goNext}
          disabled={isNextBlocked}
          className="rounded-md bg-cyan-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-cyan-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {nextButtonLabel}
        </button>
      </>
    );
  }

  function renderBackButton() {
    return (
      <button
        type="button"
        onClick={goBack}
        disabled={isFirstStep}
        className="rounded-md border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
      >
        Back
      </button>
    );
  }

  function renderNextButton() {
    return (
      <button
        type="button"
        onClick={goNext}
        disabled={isNextBlocked}
        className="rounded-md bg-cyan-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-cyan-800 disabled:cursor-not-allowed disabled:bg-slate-300"
      >
        {nextButtonLabel}
      </button>
    );
  }

  return (
    <main className="min-h-screen bg-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <header className="mb-6 rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-cyan-700">
                Pharma Compliance Validation
              </p>
              <h1 className="mt-2 text-3xl font-bold text-slate-950 sm:text-4xl">
                Validation Traceability Matrix
              </h1>
              <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600">
                Manage upload, document identification, requirement extraction,
                semantic mapping, gap review, and RTM generation in one controlled
                validation workflow.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:min-w-72">
              <div className="rounded-md bg-slate-50 p-4">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Documents
                </p>
                <p className="mt-2 text-2xl font-bold text-slate-950">
                  {uploadedCount}
                </p>
              </div>
              <div className="rounded-md bg-slate-50 p-4">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Stage
                </p>
                <p className="mt-2 text-2xl font-bold text-cyan-800">
                  {currentStep + 1}/{workflowSteps.length}
                </p>
              </div>
            </div>
          </div>
        </header>

        <Stepper
          steps={workflowSteps}
          currentStep={currentStep}
          onStepSelect={handleStepSelect}
          canAccessStep={canAccessStep}
          getStepStatus={getStepStatus}
        />

        <div className="mt-6 grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
          <div className="hidden lg:block">
            <WorkflowSidebar
              steps={workflowSteps}
              currentStep={currentStep}
              onStepSelect={handleStepSelect}
              canAccessStep={canAccessStep}
              getStepStatus={getStepStatus}
            />
          </div>
          <div className="space-y-4">
            <div className="flex flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Current Step
                </p>
                <p className="mt-1 text-sm font-semibold text-slate-950">
                  {workflowSteps[currentStep]}
                </p>
              </div>
              <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center">
                {isLastStep ? renderBackButton() : renderNavigationControls()}
              </div>
            </div>
            {activeStep}
          </div>
        </div>

        <footer className="mt-8 flex flex-col-reverse gap-3 border-t border-slate-200 pt-5 sm:flex-row sm:items-center sm:justify-between">
          {renderBackButton()}

          <div className="text-sm font-medium text-slate-500">
            {workflowSteps[currentStep]}
          </div>

          {!isLastStep && renderNextButton()}
        </footer>
      </div>
    </main>
  );
}

export default App;
