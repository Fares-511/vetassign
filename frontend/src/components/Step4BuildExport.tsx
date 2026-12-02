import { useState } from 'react'
import {
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  FileText,
  Loader2,
  PenLine,
  RefreshCw,
  RotateCcw,
} from 'lucide-react'
import { regenerateSingleSection } from '../api/client'
import { TRANSLATIONS, type UILang } from '../i18n/translations'
import type { JobRecord, SSEProgressEvent } from '../types/assignment'

interface Step4Props {
  job: JobRecord | null
  isGenerating: boolean
  progressEvents: SSEProgressEvent[]
  errorMsg: string | null
  lang: UILang
  onJobUpdated: (updated: JobRecord) => void
  onStartOver: () => void
}

export function Step4BuildExport({
  job,
  isGenerating,
  progressEvents,
  errorMsg,
  lang,
  onJobUpdated,
  onStartOver,
}: Step4Props) {
  const t = TRANSLATIONS[lang]
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({})
  const [openEditorId, setOpenEditorId] = useState<string | null>(null)
  const [regenId, setRegenId] = useState<string | null>(null)
  const [instructions, setInstructions] = useState<Record<string, string>>({})
  const [regenError, setRegenError] = useState<string | null>(null)
  const [downloadVersion, setDownloadVersion] = useState(1)

  const latestEvent = progressEvents[progressEvents.length - 1]
  const isCompleted = !isGenerating && job?.status === 'completed'
  const currentPct = isGenerating ? (latestEvent?.progress ?? 12) : isCompleted ? 100 : 0

  const stages = [
    { id: 'draft', label: t.stageDrafting, threshold: 10 },
    { id: 'table', label: t.stageTables, threshold: 70 },
    { id: 'format', label: t.stageFormatting, threshold: 80 },
    { id: 'export', label: t.stageExport, threshold: 90 },
  ]

  const toggleExpand = (secId: string) => {
    setExpandedIds((prev) => ({
      ...prev,
      [secId]: prev[secId] === false ? true : !(prev[secId] ?? true),
    }))
  }

  const handleRegenerateSection = async (sectionId: string) => {
    if (!job) return
    setRegenId(sectionId)
    setRegenError(null)
    try {
      const res = await regenerateSingleSection(job.job_id, {
        section_id: sectionId,
        instruction: instructions[sectionId]?.trim() || undefined,
      })
      const nextSections = job.sections.map((s) => (s.id === sectionId ? res.section : s))
      onJobUpdated({
        ...job,
        sections: nextSections,
        formatted_references: res.formatted_references,
        pdf_engine_used: res.pdf_engine_used ?? job.pdf_engine_used,
      })
      setDownloadVersion((v) => v + 1)
      setOpenEditorId(null)
    } catch (err) {
      setRegenError(err instanceof Error ? err.message : 'Could not update section')
    } finally {
      setRegenId(null)
    }
  }

  const totalWords = job?.sections.reduce((acc, s) => acc + s.word_count, 0) ?? 0
  const includedFigs = job?.checkpoint?.images.filter((i) => i.included) ?? []

  return (
    <div className="space-y-6">
      <div className="glass-card-3d animate-fade-up p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t.step4Title}</h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{t.step4Subtitle}</p>
          </div>
          <button
            type="button"
            onClick={onStartOver}
            className="btn-3d-secondary !px-4 !py-2 !text-xs"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>{t.startNewBtn}</span>
          </button>
        </div>

        {/* Visual 4-Stage Editorial Progress Tracker */}
        <div className="mt-5 rounded-xl border border-slate-200/90 bg-white/75 p-4 shadow-inner dark:border-slate-800 dark:bg-slate-950/70">
          <div className="flex items-center justify-between text-sm font-semibold">
            <span className="flex items-center gap-2 text-[#0F766E] dark:text-teal-300">
              {isGenerating ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <CheckCircle2 className="h-4 w-4 animate-scale-in text-emerald-600" />
              )}
              <span>
                {latestEvent?.message ||
                  (isCompleted ? t.readyToPrint : 'Preparing your paper sections...')}
              </span>
            </span>
            <span className="font-bold text-slate-700 dark:text-slate-300">{currentPct}%</span>
          </div>

          <div className="mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
            <div
              className={`h-full rounded-full transition-all duration-500 ease-out ${
                isGenerating ? 'progress-shimmer animate-shimmer' : 'bg-emerald-600'
              }`}
              style={{ width: `${currentPct}%` }}
            />
          </div>

          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
            {stages.map((st, idx) => {
              const nextThreshold = stages[idx + 1]?.threshold ?? 100
              const done = isCompleted || currentPct >= nextThreshold
              const active = isGenerating && currentPct >= st.threshold && currentPct < nextThreshold
              return (
                <div
                  key={st.id}
                  className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-semibold transition-all duration-300 ${
                    done
                      ? 'border-emerald-200 bg-emerald-50/80 text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-emerald-300'
                      : active
                        ? '-translate-y-0.5 border-[#0F766E] bg-white text-[#0F766E] shadow-sm dark:border-teal-500 dark:bg-slate-900 dark:text-teal-300'
                        : 'border-slate-200/70 bg-white/50 text-slate-400 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-500'
                  }`}
                >
                  <span
                    className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${
                      done
                        ? 'bg-emerald-600 text-white'
                        : active
                          ? 'animate-pulse bg-[#0F766E] text-white'
                          : 'bg-slate-200 text-slate-500 dark:bg-slate-800'
                    }`}
                  >
                    {done ? <Check className="h-3 w-3" /> : idx + 1}
                  </span>
                  <span className="truncate">{st.label}</span>
                </div>
              )
            })}
          </div>
        </div>

        {errorMsg && (
          <div className="mt-4 animate-scale-in rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300">
            {errorMsg}
          </div>
        )}
      </div>

      {/* Export Action Bar & Stats */}
      {job && job.status === 'completed' && (
        <>
          <div className="animate-scale-in flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-200/90 bg-gradient-to-r from-emerald-50/90 via-white/85 to-teal-50/85 p-5 shadow-3d-card backdrop-blur-xl dark:border-emerald-900/60 dark:from-emerald-950/40 dark:via-slate-900/85 dark:to-teal-950/40 dark:shadow-3d-card-dark">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-semibold text-white shadow-xs">
                  {t.readyToPrint}
                </span>
                <div className="text-sm font-bold text-slate-900 dark:text-white" dir="ltr">
                  {job.request.title}
                </div>
              </div>
              <div className="flex flex-wrap gap-3 text-xs font-medium text-slate-600 dark:text-slate-300">
                <span>
                  {totalWords.toLocaleString()} {t.wordCountLabel}
                </span>
                <span>•</span>
                <span>
                  {job.sections.length} {t.sectionsLabel}
                </span>
                <span>•</span>
                <span>
                  {job.tables.length} {t.tablesLabel}
                </span>
                <span>•</span>
                <span>
                  {includedFigs.length} {t.figuresLabel}
                </span>
              </div>
            </div>

            <div className="flex flex-wrap gap-3">
              <a
                href={`/api/assignments/${encodeURIComponent(job.job_id)}/download/docx?v=${downloadVersion}`}
                className="btn-3d-primary"
              >
                <Download className="h-4 w-4" />
                <span>{t.downloadDocx}</span>
              </a>

              <a
                href={`/api/assignments/${encodeURIComponent(job.job_id)}/download/pdf?v=${downloadVersion}`}
                className="btn-3d-secondary"
              >
                <FileText className="h-4 w-4 text-rose-600" />
                <span>{t.downloadPdf}</span>
              </a>
            </div>
          </div>

          {regenError && (
            <div className="animate-scale-in rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300">
              {regenError}
            </div>
          )}

          {/* Expandable Document Preview + Clean Update Section Drawer */}
          <div dir="ltr" className="space-y-4">
            {job.sections.map((sec) => {
              const isOpen = expandedIds[sec.id] ?? true
              const secTables = job.tables.filter((tbl) => tbl.placement_section_id === sec.id)
              const secImages = includedFigs.filter((im) => im.section_id === sec.id)
              const isSectionRegen = regenId === sec.id
              const isEditorOpen = openEditorId === sec.id

              return (
                <article
                  key={sec.id}
                  className="glass-card-3d overflow-hidden hover:shadow-3d-hover"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200/70 bg-slate-50/70 px-5 py-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                    <button
                      type="button"
                      onClick={() => toggleExpand(sec.id)}
                      className="flex items-center gap-2 text-left font-bold text-slate-900 dark:text-white"
                    >
                      {isOpen ? (
                        <ChevronUp className="h-4 w-4 text-slate-500" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-slate-500" />
                      )}
                      <span>{sec.title}</span>
                      <span className="rounded bg-slate-200/70 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                        {sec.word_count} {t.wordCountLabel}
                      </span>
                    </button>

                    <button
                      type="button"
                      disabled={isSectionRegen}
                      onClick={() => setOpenEditorId(isEditorOpen ? null : sec.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition-all hover:-translate-y-0.5 hover:border-[#0F766E] hover:text-[#0F766E] active:scale-95 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                    >
                      {isSectionRegen ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-[#0F766E]" />
                      ) : (
                        <PenLine className="h-3.5 w-3.5 text-[#0F766E]" />
                      )}
                      <span>{isSectionRegen ? t.regenerating : t.regenerateSectionBtn}</span>
                    </button>
                  </div>

                  {isEditorOpen && (
                    <div className="animate-slide-down flex flex-wrap items-center gap-2 border-b border-teal-100 bg-teal-50/60 px-5 py-3 dark:border-teal-900/50 dark:bg-teal-950/25">
                      <input
                        type="text"
                        value={instructions[sec.id] ?? ''}
                        placeholder={t.regenInstructionPlaceholder}
                        onChange={(e) =>
                          setInstructions((prev) => ({ ...prev, [sec.id]: e.target.value }))
                        }
                        className="min-w-[220px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs outline-none focus:border-[#0F766E] dark:border-slate-700 dark:bg-slate-900"
                      />
                      <button
                        type="button"
                        disabled={isSectionRegen}
                        onClick={() => handleRegenerateSection(sec.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F766E] px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-teal-800 active:scale-95 disabled:opacity-50"
                      >
                        {isSectionRegen ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <RefreshCw className="h-3.5 w-3.5" />
                        )}
                        <span>{t.applyChangesBtn}</span>
                      </button>
                      <button
                        type="button"
                        disabled={isSectionRegen}
                        onClick={() => setOpenEditorId(null)}
                        className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-200/60 dark:hover:bg-slate-800"
                      >
                        {t.cancelBtn}
                      </button>
                    </div>
                  )}

                  {isOpen && (
                    <div className="space-y-4 p-5 sm:p-6">
                      <div className="space-y-3 font-academic text-[15px] leading-relaxed text-slate-800 dark:text-slate-200">
                        {sec.paragraphs.map((p, idx) => (
                          <p key={idx} className="text-justify">
                            {p}
                          </p>
                        ))}

                        {sec.subsections.map((sub, sIdx) => (
                          <div key={sIdx} className="mt-4 space-y-2">
                            <h3 className="text-base font-bold text-[#0F766E] dark:text-teal-400">
                              {sub.heading}
                            </h3>
                            {sub.paragraphs.map((sp, spIdx) => (
                              <p key={spIdx} className="text-justify">
                                {sp}
                              </p>
                            ))}
                          </div>
                        ))}
                      </div>

                      {secTables.map((tbl) => (
                        <div key={tbl.id} className="overflow-x-auto pt-2">
                          <div className="mb-2 text-xs font-bold text-[#0F4C5C] dark:text-teal-300">
                            Table: {tbl.title}
                          </div>
                          <table className="w-full border-collapse text-left text-xs">
                            <thead>
                              <tr className="bg-[#0F766E] text-white">
                                {tbl.headers.map((h, hi) => (
                                  <th
                                    key={hi}
                                    className="border border-slate-300 px-3 py-2 font-semibold dark:border-slate-700"
                                  >
                                    {h}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {tbl.rows.map((row, ri) => (
                                <tr
                                  key={ri}
                                  className="odd:bg-white even:bg-slate-50 dark:odd:bg-slate-900 dark:even:bg-slate-950"
                                >
                                  {row.map((cell, ci) => (
                                    <td
                                      key={ci}
                                      className="border border-slate-200 px-3 py-2 align-top text-slate-700 dark:border-slate-800 dark:text-slate-300"
                                    >
                                      {cell}
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                          {tbl.footnote && (
                            <p className="mt-1.5 text-[11px] italic text-slate-500">
                              {tbl.footnote}
                            </p>
                          )}
                        </div>
                      ))}

                      {secImages.map((img) => (
                        <figure
                          key={img.id}
                          className="mx-auto max-w-lg rounded-xl border border-slate-200 bg-white/80 p-3 text-center shadow-xs transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-950/80"
                        >
                          <img
                            src={img.selected.public_url || img.selected.url}
                            alt={img.caption}
                            className="mx-auto max-h-64 rounded-lg object-contain"
                          />
                          <figcaption className="mt-2 font-academic text-xs text-slate-700 dark:text-slate-300">
                            <strong>Figure {img.figure_number}:</strong> <em>{img.caption}</em>{' '}
                            <span className="text-slate-500">
                              (Source: {img.selected.attribution})
                            </span>
                          </figcaption>
                        </figure>
                      ))}
                    </div>
                  )}
                </article>
              )
            })}

            {/* Formatted References */}
            {job.formatted_references.length > 0 && (
              <section className="glass-card-3d p-5 sm:p-6">
                <h2 className="border-b border-slate-200 pb-2 font-academic text-lg font-bold text-[#0F4C5C] dark:border-slate-800 dark:text-teal-300">
                  {t.referencesPreviewTitle}
                </h2>
                <ol className="mt-3 space-y-2 font-academic text-sm text-slate-700 dark:text-slate-300">
                  {job.formatted_references.map((ref, idx) => (
                    <li key={idx} className="pl-4 -indent-4 leading-relaxed">
                      {ref}
                    </li>
                  ))}
                </ol>
              </section>
            )}
          </div>
        </>
      )}
    </div>
  )
}
