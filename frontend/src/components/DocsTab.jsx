import React, { useEffect, useRef, useState } from "react";
import { ClientsAPI } from "../lib/api";
import { Upload, FileText } from "lucide-react";
import { formatDate } from "../lib/utils";
import { toast } from "sonner";

export default function DocsTab({ clientName, refreshKey, onChanged }) {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef(null);

  const load = () => {
    setLoading(true);
    ClientsAPI.docs(clientName)
      .then(setDocs)
      .finally(() => setLoading(false));
  };

  useEffect(load, [clientName, refreshKey]);

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      await ClientsAPI.uploadDoc(clientName, file);
      toast.success(`Uploaded ${file.name}`);
      load();
      onChanged && onChanged();
    } catch (err) {
      toast.error("Upload failed");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <div className="text-[10px] uppercase tracking-widest text-text-tertiary font-semibold">
          Documents
        </div>
        <button
          data-testid="upload-doc-btn"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="inline-flex items-center gap-2 text-sm font-medium bg-text-primary hover:bg-black text-white px-4 py-2 rounded-full transition-all disabled:opacity-40"
        >
          <Upload className="w-4 h-4" />
          {uploading ? "Uploading…" : "Upload"}
        </button>
        <input
          ref={inputRef}
          type="file"
          onChange={handleUpload}
          className="hidden"
        />
      </div>
      <h2 className="font-display text-3xl tracking-tight text-text-primary mb-10">
        Context documents.
      </h2>

      {loading ? (
        <div className="text-text-tertiary text-sm">Loading…</div>
      ) : !docs.length ? (
        <div className="text-text-tertiary text-sm py-10">
          No documents uploaded yet.
        </div>
      ) : (
        <div className="space-y-3">
          {docs.map((d) => (
            <div
              key={d.filename}
              data-testid={`doc-row-${d.filename}`}
              className="bg-surface border border-border rounded-xl p-4 shadow-card flex items-center gap-4"
            >
              <div className="w-10 h-10 rounded-lg bg-accent-subtle text-accent grid place-items-center">
                <FileText className="w-4 h-4" />
              </div>
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium text-text-primary truncate">
                  {d.filename}
                </div>
                <div className="text-xs text-text-tertiary mt-0.5">
                  {(d.size / 1024).toFixed(1)} KB · {formatDate(d.modified)}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
