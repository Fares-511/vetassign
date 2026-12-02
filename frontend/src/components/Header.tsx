import { Box, Moon, Sun, Languages, Stethoscope, AlertTriangle } from 'lucide-react'
import { TRANSLATIONS, type UILang } from '../i18n/translations'
import type { HealthStatus } from '../types/assignment'

interface HeaderProps {
  lang: UILang
  onToggleLang: () => void
  darkMode: boolean
  onToggleDark: () => void
  enable3D: boolean
  onToggle3D: () => void
  health: HealthStatus | null
}

export function Header({
  lang,
  onToggleLang,
  darkMode,
  onToggleDark,
  enable3D,
  onToggle3D,
  health,
}: HeaderProps) {
  const t = TRANSLATIONS[lang]

  return (
    <header className="sticky top-0 z-30 border-b border-white/70 bg-white/80 shadow-xs backdrop-blur-xl transition-colors duration-300 dark:border-slate-800/80 dark:bg-slate-900/80">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="group flex items-center gap-3">
          <div
            className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-teal-500 via-[#0F766E] to-teal-900 text-white transition-transform duration-300 group-hover:-rotate-6 group-hover:scale-105"
            style={{
              boxShadow:
                '0 4px 0 #0a4f4a, 0 8px 16px -4px rgba(15, 118, 110, 0.45), inset 0 1px 0 rgba(255,255,255,0.35)',
            }}
          >
            <Stethoscope className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                {t.appName}
              </span>
              <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E] ring-1 ring-teal-200/80 dark:bg-teal-950/60 dark:text-teal-300 dark:ring-teal-800">
                {t.portalBadge}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">{t.tagline}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {health && (
            <div
              className={`hidden items-center gap-2 rounded-full px-3 py-1 text-xs font-medium transition-all md:flex ${
                health.has_cloud_llm_key
                  ? 'bg-emerald-50/90 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800'
                  : 'bg-amber-50 text-amber-800 ring-1 ring-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:ring-amber-800'
              }`}
            >
              {health.has_cloud_llm_key ? (
                <>
                  <span className="relative flex h-2 w-2">
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                    <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
                  </span>
                  <span>{t.serviceOnline}</span>
                </>
              ) : (
                <>
                  <AlertTriangle className="h-3.5 w-3.5" />
                  <span>{t.serviceOffline}</span>
                </>
              )}
            </div>
          )}

          <button
            type="button"
            onClick={onToggle3D}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-all duration-200 hover:-translate-y-0.5 active:scale-95 ${
              enable3D
                ? 'border-[#0F766E] bg-teal-50/90 text-[#0F766E] shadow-xs dark:border-teal-500 dark:bg-teal-950/60 dark:text-teal-300'
                : 'border-slate-200 bg-white text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'
            }`}
            title="Toggle 3D Effects"
          >
            <Box className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">{t.mode3DOn}</span>
            <span className="sm:hidden">3D</span>
          </button>

          <button
            type="button"
            onClick={onToggleLang}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition-all duration-200 hover:-translate-y-0.5 hover:border-teal-300 hover:bg-slate-50 active:scale-95 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-teal-700 dark:hover:bg-slate-700"
            title="Switch Language (Arabic / English)"
          >
            <Languages className="h-4 w-4 text-[#0F766E] dark:text-teal-400" />
            <span>{lang === 'en' ? 'العربية' : 'English'}</span>
          </button>

          <button
            type="button"
            onClick={onToggleDark}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 transition-all duration-200 hover:-translate-y-0.5 hover:rotate-12 hover:border-teal-300 hover:bg-slate-50 active:scale-95 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-teal-700 dark:hover:bg-slate-700"
            aria-label="Toggle Theme"
          >
            {darkMode ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  )
}
