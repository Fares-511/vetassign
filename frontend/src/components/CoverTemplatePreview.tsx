import { CheckCircle2 } from 'lucide-react'
import type { CoverTemplateId } from '../types/assignment'
import { Tilt3D } from './three/Tilt3D'

interface CoverTemplatePreviewProps {
  template: CoverTemplateId
  selected: boolean
  label: string
  universityName: string
  studentName?: string
  title: string
  enable3D?: boolean
  onSelect: () => void
}

export function CoverTemplatePreview({
  template,
  selected,
  label,
  universityName,
  studentName,
  title,
  enable3D = true,
  onSelect,
}: CoverTemplatePreviewProps) {
  const shortTitle = title.trim() || 'Veterinary Academic Paper'
  const shortUni = universityName.trim() || 'Cairo University'
  const shortStudent = studentName?.trim() || 'Student Name'

  return (
    <Tilt3D disabled={!enable3D} maxTilt={9} scale={1.02} className="rounded-xl">
      <button
        type="button"
        onClick={onSelect}
        className={`group flex w-full flex-col items-stretch rounded-xl border p-3 text-start transition-all duration-300 active:scale-[0.99] ${
          selected
            ? 'border-[#0F766E] bg-teal-50/80 shadow-3d-hover ring-2 ring-[#0F766E]/30 dark:border-teal-500 dark:bg-teal-950/40'
            : 'border-slate-200/90 bg-white/90 hover:border-teal-300 hover:shadow-card dark:border-slate-800 dark:bg-slate-900/90 dark:hover:border-slate-700'
        }`}
      >
        <div
          dir="ltr"
          style={{ transform: enable3D ? 'translateZ(18px)' : undefined }}
          className="mb-2.5 flex h-36 w-full flex-col justify-between overflow-hidden rounded-lg border border-slate-200 bg-white p-2.5 text-[9px] text-slate-800 shadow-sm transition-transform duration-300"
        >
          {template === 'classic_formal' && (
            <div className="flex h-full flex-col justify-between border-2 border-double border-[#0F4C5C] p-2 text-center">
              <div>
                <div className="truncate font-bold uppercase text-[#0F4C5C]">{shortUni}</div>
                <div className="text-[7.5px] text-slate-500">Faculty of Veterinary Medicine</div>
              </div>
              <div className="line-clamp-2 border-y border-slate-200 py-1 font-academic text-[9px] font-bold text-slate-900">
                {shortTitle}
              </div>
              <div className="truncate text-[7px] font-medium text-slate-600">{shortStudent}</div>
            </div>
          )}

          {template === 'modern_bordered' && (
            <div className="flex h-full flex-col justify-between">
              <div className="-mx-2.5 -mt-2.5 bg-[#0F766E] px-2.5 py-1.5 text-white">
                <div className="truncate text-[8px] font-bold uppercase">{shortUni}</div>
                <div className="text-[7px] text-teal-100">Faculty of Veterinary Medicine</div>
              </div>
              <div className="my-1 border-l-2 border-[#0F766E] pl-2">
                <div className="line-clamp-2 font-academic text-[9px] font-bold text-slate-900">
                  {shortTitle}
                </div>
              </div>
              <div className="flex items-center justify-between rounded border border-slate-200 bg-teal-50/50 px-1.5 py-1 text-[7px] text-slate-700">
                <span className="font-semibold text-[#0F766E]">Student</span>
                <span className="max-w-[75px] truncate">{shortStudent}</span>
              </div>
            </div>
          )}

          {template === 'clean_minimal' && (
            <div className="flex h-full flex-col justify-between border-t-2 border-slate-900 pt-1.5">
              <div>
                <div className="truncate font-semibold text-slate-900">{shortUni}</div>
                <div className="text-[7px] text-slate-500">Faculty of Veterinary Medicine</div>
              </div>
              <div className="line-clamp-2 border-b border-slate-200 pb-1.5 font-academic text-[9.5px] font-bold text-slate-900">
                {shortTitle}
              </div>
              <div className="truncate text-[7px] text-slate-500">{shortStudent}</div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">{label}</span>
          {selected ? (
            <CheckCircle2 className="h-4 w-4 animate-scale-in text-[#0F766E] dark:text-teal-400" />
          ) : (
            <span className="h-3.5 w-3.5 rounded-full border border-slate-300 dark:border-slate-700" />
          )}
        </div>
      </button>
    </Tilt3D>
  )
}
