import { useState, type ChangeEvent } from 'react'
import { ArrowLeft, BookOpenCheck, Loader2, SlidersHorizontal, Upload, X } from 'lucide-react'
import { uploadLogo } from '../api/client'
import { TRANSLATIONS, type UILang } from '../i18n/translations'
import type { AssignmentRequest, CitationMode, CoverTemplateId } from '../types/assignment'
import { CoverTemplatePreview } from './CoverTemplatePreview'
import { CoverBook3D } from './three/CoverBook3D'

interface Step2Props {
  request: AssignmentRequest
  lang: UILang
  darkMode: boolean
  enable3D: boolean
  isPlanning: boolean
  planStatusMsg: string
  planProgress: number
  errorMsg: string | null
  onChange: (updater: (prev: AssignmentRequest) => AssignmentRequest) => void
  onBack: () => void
  onRunPhaseA: () => void
}

export function Step2CoverFormat({
  request,
  lang,
  darkMode,
  enable3D,
  isPlanning,
  planStatusMsg,
  planProgress,
  errorMsg,
  onChange,
  onBack,
  onRunPhaseA,
}: Step2Props) {
  const t = TRANSLATIONS[lang]
  const [logoPreviewUrl, setLogoPreviewUrl] = useState<string | null>(
    request.cover.logo_id ? `/api/assets/logos/${request.cover.logo_id}` : null,
  )
  const [logoError, setLogoError] = useState<string | null>(null)
  const [uploadingLogo, setUploadingLogo] = useState(false)

  const updateCover = (field: keyof AssignmentRequest['cover'], value: string | null) => {
    onChange((prev) => ({
      ...prev,
      cover: { ...prev.cover, [field]: value },
    }))
  }

  const handleLogoUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setLogoError(null)
    setUploadingLogo(true)
    try {
      const res = await uploadLogo(file)
      updateCover('logo_id', res.logo_id)
      setLogoPreviewUrl(res.preview_url)
    } catch (err) {
      setLogoError(err instanceof Error ? err.message : 'Logo upload failed')
    } finally {
      setUploadingLogo(false)
    }
  }

  const templates: { id: CoverTemplateId; label: string }[] = [
    { id: 'classic_formal', label: t.templateClassic },
    { id: 'modern_bordered', label: t.templateModern },
    { id: 'clean_minimal', label: t.templateMinimal },
  ]

  const citationOptions: { id: CitationMode; label: string }[] = [
    { id: 'references_only', label: t.citationReferencesOnly },
    { id: 'apa_in_text', label: t.citationApa },
    { id: 'vancouver_in_text', label: t.citationVancouver },
  ]

  return (
    <div className="space-y-6">
      <div className="glass-card-3d animate-fade-up p-5 sm:p-6">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t.step2Title}</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{t.step2Subtitle}</p>

        {/* Interactive Split: Cover Form + Live Rotatable 3D Paper */}
        <div className="mt-6 grid gap-6 lg:grid-cols-12">
          <div className={enable3D ? 'lg:col-span-7' : 'lg:col-span-12'}>
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">
              {t.coverMetadataTitle}
            </h2>
            <div className="mt-3 grid gap-3.5 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.universityName}
                </label>
                <input
                  dir="ltr"
                  type="text"
                  value={request.cover.university_name}
                  onChange={(e) => updateCover('university_name', e.target.value)}
                  className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3.5 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.facultyName}
                </label>
                <input
                  dir="ltr"
                  type="text"
                  value={request.cover.faculty_name}
                  onChange={(e) => updateCover('faculty_name', e.target.value)}
                  className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3.5 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.departmentName}
                </label>
                <input
                  dir="ltr"
                  type="text"
                  value={request.cover.department_name}
                  onChange={(e) => updateCover('department_name', e.target.value)}
                  className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3.5 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.supervisorName}
                </label>
                <input
                  dir="ltr"
                  type="text"
                  placeholder="Prof. Dr. ..."
                  value={request.cover.supervisor_name}
                  onChange={(e) => updateCover('supervisor_name', e.target.value)}
                  className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3.5 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.studentName}
                </label>
                <input
                  dir="ltr"
                  type="text"
                  value={request.cover.student_name}
                  onChange={(e) => updateCover('student_name', e.target.value)}
                  className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3.5 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                    {t.academicYear}
                  </label>
                  <input
                    dir="ltr"
                    type="text"
                    value={request.cover.academic_year}
                    onChange={(e) => updateCover('academic_year', e.target.value)}
                    className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                    {t.sectionProgram}
                  </label>
                  <input
                    dir="ltr"
                    type="text"
                    value={request.cover.section_program}
                    onChange={(e) => updateCover('section_program', e.target.value)}
                    className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.submissionDate}
                </label>
                <input
                  dir="ltr"
                  type="date"
                  value={request.cover.submission_date}
                  onChange={(e) => updateCover('submission_date', e.target.value)}
                  className="w-full rounded-xl border border-slate-300/90 bg-white/95 px-3.5 py-2 text-sm outline-none transition focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15 dark:border-slate-700 dark:bg-slate-950/90"
                />
              </div>

              {/* Logo Upload */}
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {t.uploadLogo}
                </label>
                <div className="flex items-center gap-3">
                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:-translate-y-0.5 hover:border-[#0F766E] hover:bg-teal-50/50 active:scale-95 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
                    {uploadingLogo ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Upload className="h-4 w-4 text-[#0F766E]" />
                    )}
                    <span>{t.chooseLogoBtn}</span>
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      onChange={handleLogoUpload}
                      className="hidden"
                    />
                  </label>
                  {logoPreviewUrl && (
                    <div className="flex animate-scale-in items-center gap-2">
                      <img
                        src={logoPreviewUrl}
                        alt="Logo Preview"
                        className="h-9 w-9 rounded-lg border border-slate-200 bg-white object-contain p-0.5 shadow-xs"
                      />
                      <button
                        type="button"
                        onClick={() => {
                          updateCover('logo_id', null)
                          setLogoPreviewUrl(null)
                        }}
                        className="inline-flex items-center gap-1 text-xs font-medium text-rose-600 hover:underline"
                      >
                        <X className="h-3.5 w-3.5" />
                        {t.removeLogoBtn}
                      </button>
                    </div>
                  )}
                </div>
                {logoError && <p className="mt-1 text-xs text-rose-600">{logoError}</p>}
              </div>
            </div>
          </div>

          {enable3D && (
            <div className="lg:col-span-5">
              <CoverBook3D
                cover={request.cover}
                title={request.title}
                species={request.species}
                logoUrl={logoPreviewUrl}
                darkMode={darkMode}
                enabled={enable3D}
                liveLabel={t.live3DPreview}
                dragHint={t.drag3DHint}
                resetLabel={t.reset3DView}
              />
            </div>
          )}
        </div>

        {/* Cover Page Template Picker */}
        <div className="mt-6">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">
            {t.coverTemplateLabel}
          </h2>
          <div className="grid gap-3.5 sm:grid-cols-3">
            {templates.map((tpl) => (
              <CoverTemplatePreview
                key={tpl.id}
                template={tpl.id}
                label={tpl.label}
                selected={request.cover.template === tpl.id}
                universityName={request.cover.university_name}
                studentName={request.cover.student_name}
                title={request.title}
                enable3D={enable3D}
                onSelect={() => updateCover('template', tpl.id)}
              />
            ))}
          </div>
        </div>
      </div>

      {/* Formatting Controls */}
      <div className="glass-card-3d animate-fade-up stagger-1 p-5 sm:p-6">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-[#0F766E]" />
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">
            {t.formattingControlsTitle}
          </h2>
        </div>

        <div className="mt-4 grid gap-5 md:grid-cols-2">
          <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200/90 bg-white/75 p-4 transition hover:border-teal-300 dark:border-slate-800 dark:bg-slate-950/60 dark:hover:border-slate-700">
            <input
              type="checkbox"
              checked={request.formatting.separate_intro_principles_pages}
              onChange={(e) =>
                onChange((prev) => ({
                  ...prev,
                  formatting: {
                    ...prev.formatting,
                    separate_intro_principles_pages: e.target.checked,
                  },
                }))
              }
              className="mt-1 h-4 w-4 rounded accent-[#0F766E]"
            />
            <div>
              <div className="text-sm font-semibold text-slate-900 dark:text-white">
                {t.separateIntroPrinciples}
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                {t.separateIntroHint}
              </p>
            </div>
          </label>

          <div className="space-y-4 rounded-xl border border-slate-200/90 bg-white/75 p-4 dark:border-slate-800 dark:bg-slate-950/60">
            <div className="flex items-center justify-between gap-3">
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                {t.lineSpacingLabel}
              </span>
              <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5 dark:border-slate-700 dark:bg-slate-900">
                {([1.15, 1.5] as const).map((sp) => (
                  <button
                    key={sp}
                    type="button"
                    onClick={() =>
                      onChange((prev) => ({
                        ...prev,
                        formatting: { ...prev.formatting, line_spacing: sp },
                      }))
                    }
                    className={`rounded-md px-3 py-1 text-xs font-semibold transition-all duration-150 active:scale-95 ${
                      request.formatting.line_spacing === sp
                        ? 'bg-[#0F766E] text-white shadow-xs'
                        : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                    }`}
                  >
                    {sp}×
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-300">
                <span>{t.numImagesLabel}</span>
                <span className="rounded bg-teal-100 px-2 py-0.5 font-bold text-[#0F766E] dark:bg-teal-950 dark:text-teal-300">
                  {request.formatting.num_images}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={6}
                step={1}
                value={request.formatting.num_images}
                onChange={(e) =>
                  onChange((prev) => ({
                    ...prev,
                    formatting: { ...prev.formatting, num_images: Number(e.target.value) },
                  }))
                }
                className="mt-2 w-full accent-[#0F766E]"
              />
            </div>
          </div>
        </div>

        {/* Reference Format */}
        <div className="mt-4">
          <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
            {t.citationModeLabel}
          </label>
          <div className="grid gap-2.5 sm:grid-cols-3">
            {citationOptions.map((opt) => {
              const active = request.formatting.citation_mode === opt.id
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() =>
                    onChange((prev) => ({
                      ...prev,
                      formatting: { ...prev.formatting, citation_mode: opt.id },
                    }))
                  }
                  className={`rounded-xl border px-3.5 py-2.5 text-start text-xs font-semibold transition-all duration-200 hover:-translate-y-0.5 active:scale-[0.98] ${
                    active
                      ? 'border-[#0F766E] bg-teal-50/90 text-[#0F766E] shadow-xs ring-2 ring-[#0F766E]/20 dark:border-teal-500 dark:bg-teal-950/40 dark:text-teal-300'
                      : 'border-slate-200 bg-white/90 text-slate-700 hover:border-teal-300 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300'
                  }`}
                >
                  {opt.label}
                </button>
              )
            })}
          </div>
        </div>
      </div>

      {/* Live Preparation Progress Card */}
      {isPlanning && (
        <div className="animate-scale-in rounded-2xl border border-teal-200 bg-teal-50/90 p-4 shadow-3d-card backdrop-blur-md dark:border-teal-800 dark:bg-teal-950/60">
          <div className="flex items-center justify-between text-sm font-semibold text-[#0F766E] dark:text-teal-300">
            <span className="flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin" />
              {t.planningInProgress}
            </span>
            <span>{planProgress}%</span>
          </div>
          <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">{planStatusMsg}</p>
          <div className="mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-teal-100 dark:bg-slate-800">
            <div
              className="progress-shimmer animate-shimmer h-full rounded-full transition-all duration-500 ease-out"
              style={{ width: `${Math.max(8, planProgress)}%` }}
            />
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="animate-scale-in rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300">
          {errorMsg}
        </div>
      )}

      <div className="flex items-center justify-between gap-3">
        <button
          type="button"
          disabled={isPlanning}
          onClick={onBack}
          className="btn-3d-secondary"
        >
          <ArrowLeft className="h-4 w-4 rtl:rotate-180" />
          <span>{t.backBtn}</span>
        </button>

        <button
          type="button"
          disabled={isPlanning}
          onClick={onRunPhaseA}
          className="btn-3d-primary"
        >
          {isPlanning ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <BookOpenCheck className="h-4 w-4" />
          )}
          <span>{t.runPhaseABtn}</span>
        </button>
      </div>
    </div>
  )
}
