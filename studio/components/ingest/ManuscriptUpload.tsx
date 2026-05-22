"use client";

import { useRef, useState, useCallback } from "react";
import { Upload, FileText, X } from "lucide-react";
import { cn } from "@/lib/utils";

interface ManuscriptUploadProps {
  onFileSelected: (file: File) => void;
  selectedFile: File | null;
  onClear: () => void;
}

const ACCEPTED_TYPES = [".md", ".txt", ".docx"];

export function ManuscriptUpload({
  onFileSelected,
  selectedFile,
  onClear,
}: ManuscriptUploadProps) {
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) onFileSelected(file);
    },
    [onFileSelected]
  );

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
  }, []);

  const handleInputChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) onFileSelected(file);
    },
    [onFileSelected]
  );

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  };

  if (selectedFile) {
    return (
      <div className="flex items-center justify-between rounded-xl border border-indigo-500/30 bg-indigo-500/5 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-500/20">
            <FileText className="h-5 w-5 text-indigo-400" />
          </div>
          <div>
            <p className="text-sm font-medium text-zinc-200">{selectedFile.name}</p>
            <p className="text-xs text-zinc-500">{formatBytes(selectedFile.size)}</p>
          </div>
        </div>
        <button
          onClick={onClear}
          className="rounded-md p-1.5 text-zinc-500 transition hover:bg-white/[0.06] hover:text-zinc-300"
          aria-label="Remove file"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    );
  }

  return (
    <div
      onDrop={handleDrop}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onClick={() => inputRef.current?.click()}
      className={cn(
        "flex cursor-pointer flex-col items-center justify-center gap-4 rounded-xl border-2 border-dashed px-8 py-16 transition-all",
        dragging
          ? "border-indigo-500 bg-indigo-500/10 scale-[1.01]"
          : "border-white/[0.1] bg-white/[0.02] hover:border-white/[0.2] hover:bg-white/[0.04]"
      )}
    >
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED_TYPES.join(",")}
        onChange={handleInputChange}
        className="hidden"
      />
      <div
        className={cn(
          "flex h-14 w-14 items-center justify-center rounded-2xl border transition-all",
          dragging
            ? "border-indigo-500/50 bg-indigo-500/20"
            : "border-white/[0.08] bg-white/[0.04]"
        )}
      >
        <Upload
          className={cn(
            "h-6 w-6 transition-colors",
            dragging ? "text-indigo-400" : "text-zinc-500"
          )}
        />
      </div>
      <div className="text-center">
        <p className="text-base font-medium text-zinc-200">
          Drop your manuscript here
        </p>
        <p className="mt-1 text-sm text-zinc-500">
          or click to browse — .md, .txt, .docx supported
        </p>
      </div>
      <p className="text-xs text-zinc-600">Max file size: 50 MB</p>
    </div>
  );
}
