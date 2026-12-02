import { Check } from 'lucide-react'
import { TRANSLATIONS, type UILang } from '../i18n/translations'

interface StepperProps {
  currentStep: 1 | 2 | 3 | 4
  maxVisitedStep: 1 | 2 | 3 | 4
  onStepSelect: (step: 1 | 2 | 3 | 4) => void
  lang: UILang
}

export function Stepper({ currentStep, maxVisitedStep, onStepSelect, lang }: StepperProps) {
  const t = TRANSLATIONS[lang]
  const steps: { num: 1 | 2 | 3 | 4; label: string }[] = [
    { num: 1, label: t.step1Short },
    { num: 2, label: t.step2Short },
    { num: 3, label: t.step3Short },
    { num: 4, label: t.step4Short },
  ]

  const progressWidth = `${((currentStep - 1) / 3) * 100}%`

  return (
    <nav aria-label="Progress" className="mx-auto max-w-6xl px-4 pt-5 sm:px-6">
      <div className="mb-3 hidden h-2 w-full overflow-hidden rounded-full bg-white/70 p-0.5 shadow-inner backdrop-blur-sm sm:block dark:bg-slate-800/80">
        <div
          className="h-full rounded-full bg-gradient-to-r from-[#0F766E] via-teal-500 to-emerald-400 shadow-[0_0_12px_rgba(20,184,166,0.55)] transition-all duration-500 ease-out"
          style={{ width: progressWidth }}
        />
      </div>

      <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4 sm:gap-3">
        {steps.map((s) => {
          const isCurrent = s.num === currentStep
          const isCompleted = s.num < currentStep
          const canClick = s.num <= maxVisitedStep && s.num !== currentStep

          return (
            <li key={s.num}>
              <button
                type="button"
                disabled={!canClick}
                onClick={() => canClick && onStepSelect(s.num)}
                className={`flex w-full items-center gap-2.5 rounded-xl border px-3 py-2.5 text-start backdrop-blur-md transition-all duration-200 ${
                  isCurrent
                    ? '-translate-y-0.5 border-[#0F766E] bg-white/90 text-[#0F766E] shadow-3d-card ring-2 ring-[#0F766E]/20 dark:border-teal-500 dark:bg-slate-900/90 dark:text-teal-300 dark:shadow-3d-card-dark'
                    : isCompleted
                      ? 'border-emerald-200/90 bg-white/80 text-slate-800 hover:-translate-y-1 hover:border-emerald-400 hover:shadow-card active:scale-[0.98] dark:border-emerald-900/60 dark:bg-slate-900/80 dark:text-slate-200'
                      : 'border-white/70 bg-white/60 text-slate-400 dark:border-slate-800/80 dark:bg-slate-900/50 dark:text-slate-500'
                } ${canClick ? 'cursor-pointer' : 'cursor-default'}`}
              >
                <span
                  className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold transition-transform duration-300 ${
                    isCurrent
                      ? 'scale-110 bg-gradient-to-br from-teal-500 to-[#0F766E] text-white shadow-sm'
                      : isCompleted
                        ? 'animate-scale-in bg-emerald-600 text-white'
                        : 'bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                  }`}
                >
                  {isCompleted ? <Check className="h-3.5 w-3.5" /> : s.num}
                </span>
                <span className="truncate text-xs font-semibold sm:text-sm">{s.label}</span>
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
