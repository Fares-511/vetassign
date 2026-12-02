import { useState } from 'react'
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Dna,
  Lightbulb,
  Microscope,
  ShieldAlert,
} from 'lucide-react'
import { TRANSLATIONS, type UILang } from '../i18n/translations'
import type {
  AssignmentRequest,
  DepartmentId,
  DepartmentTemplate,
  SamplePrompt,
  SpeciesOption,
} from '../types/assignment'
import { Tilt3D } from './three/Tilt3D'
import { InteractiveHero3D } from './three/InteractiveHero3D'

interface Step1Props {
  request: AssignmentRequest
  departments: DepartmentTemplate[]
  speciesOptions: SpeciesOption[]
  samplePrompts: SamplePrompt[]
  lang: UILang
  darkMode: boolean
  enable3D: boolean
  onChange: (updater: (prev: AssignmentRequest) => AssignmentRequest) => void
  onNext: () => void
}

const DEPT_ICONS: Record<DepartmentId, typeof ShieldAlert> = {
  meat_hygiene: ShieldAlert,
  theriogenology: Dna,
  infectious_diseases: BookOpen,
  pathology_parasitology: Microscope,
}

export function Step1TopicSpecs({
  request,
  departments,
  speciesOptions,
  samplePrompts,
  lang,
  darkMode,
  enable3D,
  onChange,
  onNext,
}: Step1Props) {
  const t = TRANSLATIONS[lang]
  const [flashKey, setFlashKey] = useState(0)

  const selectDepartment = (dept: DepartmentTemplate) => {
    onChange((prev) => ({
      ...prev,
      department: dept.id,
      cover: {
        ...prev.cover,
        department_name: dept.cover_department_label,
      },
    }))
  }

  const toggleSpecies = (spId: string) => {
    onChange((prev) => {
      const exists = prev.species.includes(spId)
      if (exists && prev.species.length === 1) return prev
      const next = exists ? prev.species.filter((s) => s !== spId) : [...prev.species, spId]
      return { ...prev, species: next }
    })
  }

  const applySamplePrompt = (sample: SamplePrompt) => {
    const matchedDept = departments.find((d) => d.id === sample.department)
    onChange((prev) => ({
      ...prev,
      title: sample.title,
      department: sample.department,
      species: sample.species,
      page_count: sample.page_count,
      cover: {
        ...prev.cover,
        department_name: matchedDept?.cover_department_label ?? prev.cover.department_name,
      },
    }))
    setFlashKey((k) => k + 1)
  }

  const canProceed = request.title.trim().length >= 4 && request.species.length > 0

  return (
    <div className="space-y-6">
      <div className="glass-card-3d animate-fade-up p-5 sm:p-6">
        <div className={`grid gap-6 ${enable3D ? 'lg:grid-cols-12 lg:items-center' : ''}`}>
          <div className={enable3D ? 'lg:col-span-8' : ''}>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">{t.step1Title}</h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">{t.step1Subtitle}</p>

            {/* Paper Title */}
            <div className="mt-5">
              <label className="mb-1.5 block text-sm font-semibold text-slate-800 dark:text-slate-200">
                {t.assignmentTitleLabel}
              </label>
              <input
                key={flashKey}
                dir="ltr"
                type="text"
                value={request.title}
                onChange={(e) => onChange((prev) => ({ ...prev, title: e.target.value }))}
                placeholder={t.assignmentTitlePlaceholder}
                className={`w-full rounded-xl border border-slate-300/90 bg-white/95 px-4 py-3 text-sm text-slate-900 shadow-xs outline-none transition-all duration-200 focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/20 dark:border-slate-700 dark:bg-slate-950/90 dark:text-white ${
                  flashKey > 0 ? 'animate-flash-ring border-[#0F766E]' : ''
                }`}
              />
            </div>

            {/* Suggested Topics */}
            <div className="mt-4">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                <Lightbulb className="h-3.5 w-3.5 text-[#0F766E] dark:text-teal-400" />
                <span>{t.samplePromptsLabel}</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {samplePrompts.map((sp) => {
                  const isSelectedSample = request.title === sp.title
                  return (
                    <button
                      key={sp.id}
                      type="button"
                      dir="ltr"
                      onClick={() => applySamplePrompt(sp)}
                      className={`rounded-lg border px-3 py-1.5 text-left text-xs font-medium transition-all duration-200 hover:-translate-y-0.5 active:scale-[0.98] ${
                        isSelectedSample
                          ? 'border-[#0F766E] bg-teal-50/90 text-[#0F766E] shadow-xs dark:border-teal-500 dark:bg-teal-950/50 dark:text-teal-300'
                          : 'border-slate-200 bg-white/80 text-slate-700 hover:border-[#0F766E] hover:bg-teal-50/50 hover:text-[#0F766E] dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-300 dark:hover:border-teal-500 dark:hover:text-teal-300'
                      }`}
                    >
                      {sp.title}
                    </button>
                  )
                })}
              </div>
            </div>
          </div>

          {enable3D && (
            <div className="lg:col-span-4">
              <InteractiveHero3D
                department={request.department}
                darkMode={darkMode}
                enabled={enable3D}
                isArabic={lang === 'ar'}
                hintText={t.hero3DHint}
              />
            </div>
          )}
        </div>
      </div>

      {/* 3D Interactive Department Cards */}
      <div className="glass-card-3d animate-fade-up stagger-1 p-5 sm:p-6">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">
          {t.departmentLabel}
        </h2>
        <div className="mt-3 grid gap-3.5 sm:grid-cols-2">
          {departments.map((dept) => {
            const Icon = DEPT_ICONS[dept.id] ?? BookOpen
            const active = request.department === dept.id
            return (
              <Tilt3D key={dept.id} disabled={!enable3D} maxTilt={7} scale={1.018} className="rounded-xl">
                <button
                  type="button"
                  onClick={() => selectDepartment(dept)}
                  className={`preserve-3d group relative flex h-full w-full items-start gap-3.5 rounded-xl border p-4 text-start transition-all duration-200 active:scale-[0.99] ${
                    active
                      ? 'border-[#0F766E] bg-teal-50/80 shadow-3d-hover ring-2 ring-[#0F766E]/25 dark:border-teal-500 dark:bg-teal-950/40'
                      : 'border-slate-200/90 bg-white/90 hover:border-teal-300 hover:shadow-card dark:border-slate-800 dark:bg-slate-950/70 dark:hover:border-slate-700'
                  }`}
                >
                  <div
                    style={{ transform: enable3D ? 'translateZ(24px)' : undefined }}
                    className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 ${
                      active
                        ? 'bg-gradient-to-br from-teal-500 to-[#0F766E] text-white shadow-md'
                        : 'bg-slate-100 text-slate-600 shadow-xs dark:bg-slate-800 dark:text-slate-300'
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <div className="min-w-0 flex-1" style={{ transform: enable3D ? 'translateZ(12px)' : undefined }}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {lang === 'ar' ? dept.name_ar : dept.name_en}
                      </span>
                      {active && (
                        <CheckCircle2 className="h-4 w-4 shrink-0 animate-scale-in text-[#0F766E] dark:text-teal-400" />
                      )}
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                      {lang === 'ar' ? dept.short_description_ar : dept.short_description_en}
                    </p>
                    <div className="mt-2 truncate text-[11px] font-medium text-[#0F766E] dark:text-teal-400">
                      {t.includesTable}{' '}
                      <span dir="ltr">{dept.auto_table.title_template}</span>
                    </div>
                  </div>
                </button>
              </Tilt3D>
            )
          })}
        </div>
      </div>

      {/* Animal Groups & Paper Length */}
      <div className="animate-fade-up stagger-2 grid gap-6 md:grid-cols-3">
        <div className="glass-card-3d p-5 md:col-span-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">
            {t.speciesLabel}
          </h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {speciesOptions.map((sp) => {
              const selected = request.species.includes(sp.id)
              return (
                <button
                  key={sp.id}
                  type="button"
                  onClick={() => toggleSpecies(sp.id)}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-all duration-150 hover:-translate-y-0.5 active:scale-95 ${
                    selected
                      ? 'border-[#0F766E] bg-gradient-to-b from-teal-600 to-[#0F766E] text-white shadow-[0_3px_0_#0a4f4a]'
                      : 'border-slate-300 bg-white/90 text-slate-700 hover:border-[#0F766E] dark:border-slate-700 dark:bg-slate-800/90 dark:text-slate-300'
                  }`}
                >
                  {lang === 'ar' ? sp.label_ar : sp.label_en}
                </button>
              )
            })}
          </div>
        </div>

        <div className="glass-card-3d p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">
              {t.pageCountLabel}
            </h2>
            <span className="rounded-lg bg-teal-50 px-2.5 py-1 text-sm font-bold text-[#0F766E] dark:bg-teal-950 dark:text-teal-300">
              {request.page_count} {t.pagesUnit}
            </span>
          </div>
          <input
            type="range"
            min={5}
            max={15}
            step={1}
            value={request.page_count}
            onChange={(e) =>
              onChange((prev) => ({ ...prev, page_count: Number(e.target.value) }))
            }
            className="mt-4 w-full accent-[#0F766E]"
          />
          <div className="mt-1 flex justify-between text-[11px] text-slate-500">
            <span>5</span>
            <span>10</span>
            <span>15</span>
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button
          type="button"
          disabled={!canProceed}
          onClick={onNext}
          className="btn-3d-primary group"
        >
          <span>{t.nextCoverFormat}</span>
          <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5 rtl:rotate-180 rtl:group-hover:-translate-x-0.5" />
        </button>
      </div>
    </div>
  )
}
