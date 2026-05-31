"use client";

import { Label } from "@/components/ui/label";
import type {
  CleanupOptions,
  NumberMode,
  BulletMode,
  HeadingMode,
  TableMode,
  UrlMode,
  WorksheetMode,
} from "@/lib/types";

interface CleanupWizardProps {
  options: CleanupOptions;
  onChange: (options: CleanupOptions) => void;
}

interface RadioGroupProps<T extends string> {
  name: string;
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string }[];
}

function RadioGroup<T extends string>({ name, value, onChange, options }: RadioGroupProps<T>) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((opt) => (
        <label
          key={opt.value}
          className={[
            "flex cursor-pointer items-center gap-2 rounded-lg border px-3.5 py-2 text-sm transition-all",
            value === opt.value
              ? "border-indigo-500/60 bg-indigo-500/10 text-indigo-300"
              : "border-white/[0.07] bg-white/[0.02] text-zinc-400 hover:border-white/[0.15] hover:text-zinc-200",
          ].join(" ")}
        >
          <input
            type="radio"
            name={name}
            value={opt.value}
            checked={value === opt.value}
            onChange={() => onChange(opt.value)}
            className="sr-only"
          />
          <span
            className={[
              "flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full border",
              value === opt.value
                ? "border-indigo-400 bg-indigo-500"
                : "border-zinc-600 bg-transparent",
            ].join(" ")}
          >
            {value === opt.value && (
              <span className="h-1.5 w-1.5 rounded-full bg-white" />
            )}
          </span>
          <span>{opt.label}</span>
        </label>
      ))}
    </div>
  );
}

const Section = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
    <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-zinc-600">{title}</p>
    {children}
  </div>
);

const SectionLabel = ({ children }: { children: React.ReactNode }) => (
  <Label className="mb-2.5 block text-sm text-zinc-300">{children}</Label>
);

export function CleanupWizard({ options, onChange }: CleanupWizardProps) {
  const set = <K extends keyof CleanupOptions>(key: K, val: CleanupOptions[K]) =>
    onChange({ ...options, [key]: val });

  return (
    <div className="space-y-4">
      <Section title="Numbers">
        <SectionLabel>How should numbers appear in narration?</SectionLabel>
        <RadioGroup<NumberMode>
          name="numbers"
          value={options.numbers}
          onChange={(v) => set("numbers", v)}
          options={[
            { value: "expand",  label: "Expand to words" },
            { value: "literal", label: "Keep literal" },
            { value: "raw",     label: "Raw (no change)" },
          ]}
        />
        <p className="mt-2 text-xs text-zinc-600">
          Expand: "$50,000" → "fifty thousand dollars" · Literal: keeps the numeral
        </p>
      </Section>

      <Section title="Bullet Lists">
        <SectionLabel>How should bullet / unordered lists be handled?</SectionLabel>
        <RadioGroup<BulletMode>
          name="bullets"
          value={options.bullets}
          onChange={(v) => set("bullets", v)}
          options={[
            { value: "prose",    label: "Convert to prose" },
            { value: "numbered", label: "Numbered list" },
            { value: "skip",     label: "Skip entirely" },
          ]}
        />
      </Section>

      <Section title="Headings">
        <SectionLabel>Should sub-headings be announced aloud?</SectionLabel>
        <RadioGroup<HeadingMode>
          name="headings"
          value={options.headings}
          onChange={(v) => set("headings", v)}
          options={[
            { value: "announce", label: "Announce heading" },
            { value: "skip",     label: "Skip silently" },
          ]}
        />
      </Section>

      <Section title="Tables">
        <SectionLabel>How should tables be narrated?</SectionLabel>
        <RadioGroup<TableMode>
          name="tables"
          value={options.tables}
          onChange={(v) => set("tables", v)}
          options={[
            { value: "announce_read", label: "Announce & read rows (default)" },
            { value: "placeholder",   label: "Skip with spoken text" },
          ]}
        />
        <p className="mt-2 text-xs text-zinc-600">
          Announce: reads each row as prose · Skip: replaces the table with your spoken text
        </p>
        {options.tables === "placeholder" && (
          <div className="mt-3">
            <label className="mb-1.5 block text-xs text-zinc-400">
              Spoken text (read aloud instead of the table)
            </label>
            <input
              type="text"
              className="w-full rounded-lg border border-white/[0.08] bg-white/[0.04] px-3 py-2 text-sm text-zinc-200 placeholder-zinc-600 focus:border-indigo-500/50 focus:outline-none"
              placeholder="Please refer to the print or digital edition for this table."
              value={options.table_custom_text ?? ""}
              onChange={(e) => set("table_custom_text", e.target.value || undefined)}
            />
          </div>
        )}
      </Section>

      <Section title="URLs & Links">
        <SectionLabel>How should web links appear in the audio?</SectionLabel>
        <RadioGroup<UrlMode>
          name="urls"
          value={options.urls}
          onChange={(v) => set("urls", v)}
          options={[
            { value: "remove",      label: "Remove" },
            { value: "placeholder", label: "Replace with spoken text" },
            { value: "keep",        label: "Keep as-is" },
          ]}
        />
        {options.urls === "placeholder" && (
          <div className="mt-3">
            <label className="mb-1.5 block text-xs text-zinc-400">
              Spoken text (read aloud instead of each URL)
            </label>
            <input
              type="text"
              className="w-full rounded-lg border border-white/[0.08] bg-white/[0.04] px-3 py-2 text-sm text-zinc-200 placeholder-zinc-600 focus:border-indigo-500/50 focus:outline-none"
              placeholder="please check the companion website for free resources"
              value={options.url_custom_text ?? ""}
              onChange={(e) => set("url_custom_text", e.target.value || undefined)}
            />
            <p className="mt-1.5 text-xs text-zinc-600">
              Every URL in the manuscript is replaced with this sentence.
            </p>
          </div>
        )}
      </Section>

      <Section title="Worksheets & Fill-ins">
        <SectionLabel>How should worksheet fill-in lines (___) be handled?</SectionLabel>
        <RadioGroup<WorksheetMode>
          name="worksheets"
          value={options.worksheets}
          onChange={(v) => set("worksheets", v)}
          options={[
            { value: "placeholder", label: "Replace with spoken text" },
            { value: "skip",        label: "Skip entirely" },
          ]}
        />
        {options.worksheets === "placeholder" && (
          <div className="mt-3">
            <label className="mb-1.5 block text-xs text-zinc-400">
              Spoken text (read aloud instead of the fill-in line)
            </label>
            <input
              type="text"
              className="w-full rounded-lg border border-white/[0.08] bg-white/[0.04] px-3 py-2 text-sm text-zinc-200 placeholder-zinc-600 focus:border-indigo-500/50 focus:outline-none"
              placeholder="please fill in the blank"
              value={options.worksheet_custom_text ?? ""}
              onChange={(e) => set("worksheet_custom_text", e.target.value || undefined)}
            />
          </div>
        )}
      </Section>
    </div>
  );
}
