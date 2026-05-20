function GapAlert({ title, description, severity = "warning" }) {
  const styles = {
    success: "border-emerald-200 bg-emerald-50 text-emerald-800",
    warning: "border-amber-200 bg-amber-50 text-amber-800",
    danger: "border-rose-200 bg-rose-50 text-rose-800",
    info: "border-cyan-200 bg-cyan-50 text-cyan-800",
  };

  return (
    <div className={`rounded-lg border p-4 ${styles[severity]}`}>
      <h3 className="font-semibold">{title}</h3>
      <p className="mt-1 text-sm leading-6">{description}</p>
    </div>
  );
}

export default GapAlert;
