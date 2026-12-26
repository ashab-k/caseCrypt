"use client";

export function VerifyButton({
  busy,
  onVerify,
}: {
  busy: boolean;
  onVerify: () => void;
}) {
  return (
    <button
      type="button"
      disabled={busy}
      onClick={onVerify}
      className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-white hover:bg-accent-hover disabled:opacity-50"
    >
      {busy ? "Verifying…" : "Verify now"}
    </button>
  );
}
