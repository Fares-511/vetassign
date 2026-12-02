import { useState } from 'react'
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  BookMarked,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileCheck2,
  Image as ImageIcon,
  ListChecks,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  X,
  ZoomIn,
} from 'lucide-react'
import { swapCuratedImage } from '../api/client'
import { TRANSLATIONS, type UILang } from '../i18n/translations'
import type {
  Citation,
  CuratedImage,
  OutlineSection,
  PhaseACheckpoint,
} from '../types/assignment'
import { Tilt3D } from './three/Tilt3D'

interface Step3Props {
  jobId: string
  checkpoint: PhaseACheckpoint
  lang: UILang
  enable3D: boolean
  isGenerating: boolean
  errorMsg: string | null
  onChangeCheckpoint: (next: PhaseACheckpoint) => void
  onBack: () => void
  onGenerate: () => void
}

export function Step3ReviewCheckpoint({
  jobId,
  checkpoint,
  lang,
  enable3D,
  isGenerating,
  errorMsg,
  onChangeCheckpoint,
  onBack,
  onGenerate,
}: Step3Props) {
  const t = TRANSLATIONS[lang]
  const [swappingId, setSwappingId] = useState<string | null>(null)
  const [swapQueries, setSwapQueries] = useState<Record<string, string>>({})
  const [swapError, setSwapError] = useState<string | null>(null)
  const [openAbstracts, setOpenAbstracts] = useState<Record<string, boolean>>({})
  const [zoomedImage, setZoomedImage] = useState<CuratedImage | null>(null)

  const updateOutline = (nextOutline: OutlineSection[]) => {
    onChangeCheckpoint({ ...checkpoint, outline: nextOutline })
  }

  const addSection = () => {
    const idx = checkpoint.outline.length + 1
    const next: OutlineSection = {
      id: `custom_sec_${Date.now().toString(36)}_${idx}`,
      title: `Additional Section ${idx}`,
      description: 'Clinical findings, key concepts, and practical management.',
      target_words: 300,
      is_intro: false,
      is_principles: false,
    }
    updateOutline([...checkpoint.outline, next])
  }

  const removeSection = (id: string) => {
    if (checkpoint.outline.length <= 1) return
    updateOutline(checkpoint.outline.filter((s) => s.id !== id))
  }

  const moveSection = (idx: number, direction: -1 | 1) => {
    const targetIdx = idx + direction
    if (targetIdx < 0 || targetIdx >= checkpoint.outline.length) return
    const copy = [...checkpoint.outline]
    const [moved] = copy.splice(idx, 1)
    copy.splice(targetIdx, 0, moved)
    updateOutline(copy)
  }

  const toggleCitation = (citId: string) => {
    const nextCitations: Citation[] = checkpoint.citations.map((c) =>
      c.id === citId ? { ...c, selected: !c.selected } : c,
    )
    onChangeCheckpoint({ ...checkpoint, citations: nextCitations })
  }

  const updateImageItem = (imgId: string, updater: (img: CuratedImage) => CuratedImage) => {
    const nextImages = checkpoint.images.map((img) => (img.id === imgId ? updater(img) : img))
    onChangeCheckpoint({ ...checkpoint, images: nextImages })
  }

  const handleSwapImage = async (img: CuratedImage, customQuery?: string) => {
    setSwappingId(img.id)
    setSwapError(null)
    try {
      const res = await swapCuratedImage(jobId, {
        section_id: img.section_id,
        image_id: img.id,
        custom_query: customQuery?.trim() || undefined,
      })
      updateImageItem(img.id, () => res.image)
    } catch (err) {
      setSwapError(err instanceof Error ? err.message : 'Could not change figure')
    } finally {
      setSwappingId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="glass-card-3d animate-fade-up p-5 sm:p-6">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t.step3Title}</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{t.step3Subtitle}</p>
      </div>

      {/* 1. Paper Sections */}
      <div className="glass-card-3d animate-fade-up stagger-1 p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ListChecks className="h-5 w-5 text-[#0F766E]" />
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              {t.outlineSectionTitle} ({checkpoint.outline.length})
            </h2>
          </div>
          <button
            type="button"
            onClick={addSection}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#0F766E] bg-white/90 px-3 py-1.5 text-xs font-semibold text-[#0F766E] transition-all hover:-translate-y-0.5 hover:bg-teal-50 active:scale-95 dark:border-teal-500 dark:bg-slate-900 dark:text-teal-300 dark:hover:bg-teal-950/40"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>{t.addSectionBtn}</span>
          </button>
        </div>

        <div dir="ltr" className="mt-4 space-y-3">
          {checkpoint.outline.map((sec, idx) => (
            <div
              key={sec.id}
              className="flex flex-col gap-2 rounded-xl border border-slate-200/90 bg-white/80 p-3.5 transition-all duration-200 hover:-translate-y-0.5 hover:border-teal-300/80 hover:bg-white hover:shadow-sm sm:flex-row sm:items-start dark:border-slate-800 dark:bg-slate-950/70 dark:hover:border-slate-700"
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#0F766E]/10 text-xs font-bold text-[#0F766E] dark:text-teal-300">
                {idx + 1}
              </span>
              <div className="flex-1 space-y-2">
                <input
                  type="text"
                  value={sec.title}
                  placeholder={t.sectionTitlePlaceholder}
                  onChange={(e) => {
                    const val = e.target.value
                    updateOutline(
                      checkpoint.outline.map((item) =>
                        item.id === sec.id
                          ? {
                              ...item,
                              title: val,
                              is_intro: val.toLowerCase().startsWith('introduction'),
                              is_principles: val.toLowerCase().includes('principles'),
                            }
                          : item,
                      ),
                    )
                  }}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-900 outline-none transition focus:border-[#0F766E] dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                <input
                  type="text"
                  value={sec.description}
                  placeholder={t.sectionDescPlaceholder}
                  onChange={(e) =>
                    updateOutline(
                      checkpoint.outline.map((item) =>
                        item.id === sec.id ? { ...item, description: e.target.value } : item,
                      ),
                    )
                  }
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600 outline-none transition focus:border-[#0F766E] dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                />
              </div>
              <div className="flex items-center gap-1 self-end sm:self-center">
                <span className="mr-1 rounded bg-slate-200/70 px-2 py-1 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                  ~{sec.target_words}w
                </span>
                <button
                  type="button"
                  disabled={idx === 0}
                  onClick={() => moveSection(idx, -1)}
                  className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-200/60 hover:text-slate-700 active:scale-90 disabled:opacity-30 dark:hover:bg-slate-800"
                  title="Move up"
                >
                  <ArrowUp className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  disabled={idx === checkpoint.outline.length - 1}
                  onClick={() => moveSection(idx, 1)}
                  className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-200/60 hover:text-slate-700 active:scale-90 disabled:opacity-30 dark:hover:bg-slate-800"
                  title="Move down"
                >
                  <ArrowDown className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  disabled={checkpoint.outline.length <= 1}
                  onClick={() => removeSection(sec.id)}
                  className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 active:scale-90 disabled:opacity-30 dark:hover:bg-rose-950/40"
                  title="Remove section"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 2. Verified Journal References */}
      <div className="glass-card-3d animate-fade-up stagger-2 p-5 sm:p-6">
        <div className="flex items-center gap-2">
          <BookMarked className="h-5 w-5 text-[#0F766E]" />
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            {t.referencesSectionTitle} ({checkpoint.citations.filter((c) => c.selected).length}/
            {checkpoint.citations.length})
          </h2>
        </div>

        <div dir="ltr" className="mt-4 space-y-2.5">
          {checkpoint.citations.map((cit) => {
            const isAbstractOpen = !!openAbstracts[cit.id]
            return (
              <div
                key={cit.id}
                className={`rounded-xl border p-3.5 transition-all duration-200 ${
                  cit.selected
                    ? 'border-slate-200/90 bg-white/90 hover:-translate-y-0.5 hover:border-teal-300/80 hover:shadow-sm dark:border-slate-700 dark:bg-slate-950/80'
                    : 'border-slate-200/60 bg-slate-50/70 opacity-55 dark:border-slate-800 dark:bg-slate-950/30'
                }`}
              >
                <div className="flex items-start gap-3">
                  <input
                    type="checkbox"
                    checked={cit.selected}
                    onChange={() => toggleCitation(cit.id)}
                    className="mt-1 h-4 w-4 cursor-pointer rounded accent-[#0F766E]"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-teal-50 px-1.5 py-0.5 text-[11px] font-bold text-[#0F766E] dark:bg-teal-950 dark:text-teal-300">
                        [{cit.index}]
                      </span>
                      {cit.pmid && (
                        <a
                          href={`https://pubmed.ncbi.nlm.nih.gov/${cit.pmid}/`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-700 transition hover:bg-sky-100 dark:bg-sky-950/60 dark:text-sky-300"
                        >
                          PMID: {cit.pmid}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      {cit.doi && (
                        <a
                          href={`https://doi.org/${cit.doi}`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 transition hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                        >
                          DOI: {cit.doi}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      <span className="text-[11px] uppercase text-slate-400">
                        {cit.source === 'pubmed' ? 'PubMed' : 'Europe PMC'}
                      </span>
                    </div>

                    <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-white">
                      {cit.title}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                      {cit.authors.slice(0, 4).join(', ')}
                      {cit.authors.length > 4 ? ' et al.' : ''} — <em>{cit.journal}</em>{' '}
                      {cit.year ? `(${cit.year})` : ''}
                    </p>
                    {cit.abstract && (
                      <div className="mt-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            setOpenAbstracts((prev) => ({ ...prev, [cit.id]: !isAbstractOpen }))
                          }
                          className="inline-flex items-center gap-1 text-xs font-medium text-[#0F766E] hover:underline dark:text-teal-400"
                        >
                          {isAbstractOpen ? (
                            <>
                              <ChevronUp className="h-3.5 w-3.5" />
                              <span>{t.hideAbstract}</span>
                            </>
                          ) : (
                            <>
                              <ChevronDown className="h-3.5 w-3.5" />
                              <span>{t.showAbstract}</span>
                            </>
                          )}
                        </button>
                        {isAbstractOpen && (
                          <p className="mt-1.5 animate-slide-down rounded-lg bg-slate-50 p-2.5 text-xs leading-relaxed text-slate-600 dark:bg-slate-900 dark:text-slate-300">
                            {cit.abstract}
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* 3. Verified Scientific Figures Gallery with 3D Tilt */}
      {checkpoint.images.length > 0 && (
        <div className="glass-card-3d animate-fade-up stagger-3 p-5 sm:p-6">
          <div className="flex items-center gap-2">
            <ImageIcon className="h-5 w-5 text-[#0F766E]" />
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              {t.imagesSectionTitle} ({checkpoint.images.filter((i) => i.included).length})
            </h2>
          </div>

          {swapError && (
            <div className="mt-3 animate-scale-in rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
              {swapError}
            </div>
          )}

          <div dir="ltr" className="mt-4 grid gap-4 md:grid-cols-2">
            {checkpoint.images.map((img) => {
              const isSwappingThis = swappingId === img.id
              return (
                <Tilt3D
                  key={img.id}
                  disabled={!enable3D || !img.included}
                  maxTilt={5}
                  scale={1.01}
                  glare={false}
                  className="rounded-xl"
                >
                  <div
                    className={`flex h-full flex-col rounded-xl border p-4 transition-all duration-200 ${
                      img.included
                        ? 'border-slate-200/90 bg-white/90 hover:border-teal-300 hover:shadow-3d-hover dark:border-slate-700 dark:bg-slate-950/85'
                        : 'border-slate-200/50 bg-slate-100/60 opacity-55 dark:border-slate-800'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setZoomedImage(img)}
                      className="group relative flex h-48 w-full cursor-zoom-in items-center justify-center overflow-hidden rounded-lg border border-slate-200 bg-white dark:border-slate-800"
                      title={t.zoomFigureHint}
                    >
                      <img
                        src={img.selected.public_url || img.selected.url}
                        alt={img.caption}
                        className={`max-h-full max-w-full object-contain transition-all duration-300 group-hover:scale-105 ${
                          isSwappingThis ? 'scale-95 opacity-40 blur-[1px]' : ''
                        }`}
                      />
                      {isSwappingThis && (
                        <div className="absolute inset-0 flex items-center justify-center bg-white/50 dark:bg-slate-950/50">
                          <Loader2 className="h-6 w-6 animate-spin text-[#0F766E]" />
                        </div>
                      )}
                      <span className="absolute top-2 left-2 rounded-md bg-slate-900/80 px-2 py-0.5 text-[11px] font-bold text-white">
                        Figure {img.figure_number}
                      </span>
                      <span className="absolute top-2 right-2 rounded-md bg-white/95 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-700 shadow-xs">
                        {img.selected.source === 'open_i' ? 'Open-i NLM' : 'Wikimedia'}
                      </span>
                      <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-md bg-slate-900/75 px-2 py-1 text-[10px] font-medium text-white opacity-0 transition-opacity duration-200 group-hover:opacity-100">
                        <ZoomIn className="h-3 w-3" />
                        <span>Zoom</span>
                      </span>
                    </button>

                    <div className="mt-3 space-y-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <label className="text-[11px] font-semibold text-slate-500">
                          {t.assignedSectionLabel}
                        </label>
                        <label className="flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-700 dark:text-slate-300">
                          <input
                            type="checkbox"
                            checked={img.included}
                            onChange={(e) =>
                              updateImageItem(img.id, (cur) => ({
                                ...cur,
                                included: e.target.checked,
                              }))
                            }
                            className="accent-[#0F766E]"
                          />
                          {t.includeRef}
                        </label>
                      </div>

                      <select
                        value={img.section_id}
                        onChange={(e) =>
                          updateImageItem(img.id, (cur) => ({ ...cur, section_id: e.target.value }))
                        }
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium outline-none focus:border-[#0F766E] dark:border-slate-700 dark:bg-slate-900"
                      >
                        {checkpoint.outline.map((sec) => (
                          <option key={sec.id} value={sec.id}>
                            {sec.title}
                          </option>
                        ))}
                      </select>

                      <div>
                        <label className="mb-1 block text-[11px] font-semibold text-slate-500">
                          {t.captionLabel}
                        </label>
                        <textarea
                          rows={2}
                          value={img.caption}
                          onChange={(e) =>
                            updateImageItem(img.id, (cur) => ({ ...cur, caption: e.target.value }))
                          }
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-[#0F766E] dark:border-slate-700 dark:bg-slate-900"
                        />
                      </div>

                      <p className="truncate text-[11px] text-slate-500" title={img.selected.attribution}>
                        Source: {img.selected.attribution}
                      </p>

                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <button
                          type="button"
                          disabled={isSwappingThis}
                          onClick={() => handleSwapImage(img)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-[#0F766E] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F766E] transition-all hover:-translate-y-0.5 hover:bg-teal-50 active:scale-95 disabled:opacity-50 dark:border-teal-500 dark:bg-slate-900 dark:text-teal-300"
                        >
                          {isSwappingThis ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <RefreshCw className="h-3.5 w-3.5" />
                          )}
                          <span>
                            {t.swapImageBtn} ({img.backups.length})
                          </span>
                        </button>

                        <div className="flex flex-1 items-center gap-1">
                          <input
                            type="text"
                            value={swapQueries[img.id] ?? ''}
                            placeholder={t.customSearchPlaceholder}
                            onChange={(e) =>
                              setSwapQueries((prev) => ({ ...prev, [img.id]: e.target.value }))
                            }
                            className="w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-[#0F766E] dark:border-slate-700 dark:bg-slate-900"
                          />
                          <button
                            type="button"
                            disabled={isSwappingThis || !(swapQueries[img.id] || '').trim()}
                            onClick={() => handleSwapImage(img, swapQueries[img.id])}
                            className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-700 active:scale-95 disabled:opacity-40 dark:bg-slate-700"
                          >
                            <Search className="h-3 w-3" />
                            <span>{t.customSearchBtn}</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </Tilt3D>
              )
            })}
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="animate-scale-in rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300">
          {errorMsg}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          disabled={isGenerating}
          onClick={onBack}
          className="btn-3d-secondary"
        >
          <ArrowLeft className="h-4 w-4 rtl:rotate-180" />
          <span>{t.backBtn}</span>
        </button>

        <button
          type="button"
          disabled={isGenerating}
          onClick={onGenerate}
          className="btn-3d-primary"
        >
          {isGenerating ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <FileCheck2 className="h-4 w-4" />
          )}
          <span>{t.generateFullBtn}</span>
        </button>
      </div>

      {/* Interactive Figure Zoom Lightbox Modal */}
      {zoomedImage && (
        <div
          onClick={() => setZoomedImage(null)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm"
        >
          <div
            dir="ltr"
            onClick={(e) => e.stopPropagation()}
            className="animate-scale-in relative max-h-[90vh] w-full max-w-3xl overflow-hidden rounded-2xl border border-slate-700 bg-white p-4 shadow-2xl dark:bg-slate-900"
          >
            <div className="mb-3 flex items-center justify-between">
              <span className="rounded-lg bg-teal-50 px-2.5 py-1 text-xs font-bold text-[#0F766E] dark:bg-teal-950 dark:text-teal-300">
                Figure {zoomedImage.figure_number} •{' '}
                {zoomedImage.selected.width}×{zoomedImage.selected.height}px
              </span>
              <button
                type="button"
                onClick={() => setZoomedImage(null)}
                className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 dark:hover:bg-slate-800 dark:hover:text-white"
                aria-label={t.closeModal}
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex max-h-[65vh] items-center justify-center overflow-auto rounded-xl bg-slate-50 p-3 dark:bg-slate-950">
              <img
                src={zoomedImage.selected.public_url || zoomedImage.selected.url}
                alt={zoomedImage.caption}
                className="max-h-[60vh] w-auto rounded object-contain"
              />
            </div>
            <div className="mt-3 space-y-1 text-xs">
              <p className="font-semibold text-slate-900 dark:text-white">{zoomedImage.caption}</p>
              <p className="text-slate-500">Source: {zoomedImage.selected.attribution}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
