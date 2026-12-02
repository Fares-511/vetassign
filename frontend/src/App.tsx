import { useEffect, useRef, useState } from 'react'
import {
  fetchDepartments,
  fetchHealth,
  getJobRecord,
  startGeneratePhaseB,
  startPlanPhaseA,
  subscribeToJobStream,
} from './api/client'
import { Header } from './components/Header'
import { Step1TopicSpecs } from './components/Step1TopicSpecs'
import { Step2CoverFormat } from './components/Step2CoverFormat'
import { Step3ReviewCheckpoint } from './components/Step3ReviewCheckpoint'
import { Step4BuildExport } from './components/Step4BuildExport'
import { Stepper } from './components/Stepper'
import { ThreeBackdrop } from './components/three/ThreeBackdrop'
import type { UILang } from './i18n/translations'
import type {
  AssignmentRequest,
  DepartmentTemplate,
  HealthStatus,
  JobRecord,
  PhaseACheckpoint,
  SamplePrompt,
  SpeciesOption,
  SSEProgressEvent,
} from './types/assignment'

const INITIAL_REQUEST: AssignmentRequest = {
  title: 'The Most Common Zoonotic Viral Diseases Related to Meat Inspection',
  department: 'meat_hygiene',
  species: ['Ruminants / Cattle', 'Small Ruminants', 'Multi-Species Comparison'],
  page_count: 8,
  cover: {
    university_name: 'Cairo University',
    faculty_name: 'Faculty of Veterinary Medicine',
    department_name: 'Department of Food Hygiene and Control',
    supervisor_name: '',
    student_name: 'Ahmed Hassan',
    academic_year: '4th Year (BVSc)',
    section_program: 'General',
    submission_date: new Date().toISOString().slice(0, 10),
    template: 'classic_formal',
    logo_id: null,
  },
  formatting: {
    line_spacing: 1.5,
    separate_intro_principles_pages: true,
    citation_mode: 'references_only',
    num_images: 4,
  },
}

export default function App() {
  const [lang, setLang] = useState<UILang>('en')
  const [darkMode, setDarkMode] = useState(false)
  const [enable3D, setEnable3D] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem('vetassign_3d')
      return saved === null ? true : saved === 'true'
    } catch {
      return true
    }
  })
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1)
  const [maxVisitedStep, setMaxVisitedStep] = useState<1 | 2 | 3 | 4>(1)

  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [departments, setDepartments] = useState<DepartmentTemplate[]>([])
  const [speciesOptions, setSpeciesOptions] = useState<SpeciesOption[]>([])
  const [samplePrompts, setSamplePrompts] = useState<SamplePrompt[]>([])

  const [request, setRequest] = useState<AssignmentRequest>(INITIAL_REQUEST)
  const [jobId, setJobId] = useState<string | null>(null)
  const [checkpoint, setCheckpoint] = useState<PhaseACheckpoint | null>(null)
  const [jobRecord, setJobRecord] = useState<JobRecord | null>(null)

  const [isPlanning, setIsPlanning] = useState(false)
  const [planStatusMsg, setPlanStatusMsg] = useState('')
  const [planProgress, setPlanProgress] = useState(0)
  const [planError, setPlanError] = useState<string | null>(null)

  const [isGenerating, setIsGenerating] = useState(false)
  const [phaseBEvents, setPhaseBEvents] = useState<SSEProgressEvent[]>([])
  const [genError, setGenError] = useState<string | null>(null)

  const streamCleanupRef = useRef<(() => void) | null>(null)
  const lastEventIdRef = useRef<number>(0)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode)
  }, [darkMode])

  useEffect(() => {
    try {
      localStorage.setItem('vetassign_3d', String(enable3D))
    } catch {
      // ignore storage restrictions
    }
  }, [enable3D])

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {})
    fetchDepartments()
      .then((res) => {
        setDepartments(res.departments)
        setSpeciesOptions(res.species_options)
        setSamplePrompts(res.sample_prompts)
      })
      .catch(() => {})
    return () => {
      streamCleanupRef.current?.()
    }
  }, [])

  const advanceToStep = (target: 1 | 2 | 3 | 4) => {
    setStep(target)
    setMaxVisitedStep((prev) => (target > prev ? target : prev))
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleRunPhaseA = async () => {
    streamCleanupRef.current?.()
    setIsPlanning(true)
    setPlanError(null)
    setPlanProgress(5)
    setPlanStatusMsg('Preparing your outline and searching scientific journals...')

    try {
      const res = await startPlanPhaseA(request)
      setJobId(res.job_id)

      streamCleanupRef.current = subscribeToJobStream(
        res.job_id,
        {
          onProgress: (evt) => {
            if (evt.id) lastEventIdRef.current = Math.max(lastEventIdRef.current, evt.id)
            setPlanProgress(evt.progress)
            setPlanStatusMsg(evt.message)
          },
          onPhaseAComplete: async (evt) => {
            if (evt.id) lastEventIdRef.current = Math.max(lastEventIdRef.current, evt.id)
            try {
              const fullJob = await getJobRecord(res.job_id)
              setJobRecord(fullJob)
              if (fullJob.checkpoint) {
                setCheckpoint(fullJob.checkpoint)
                advanceToStep(3)
              }
            } catch (e) {
              setPlanError(e instanceof Error ? e.message : 'Could not load paper plan')
            } finally {
              setIsPlanning(false)
            }
          },
          onError: (msg) => {
            setPlanError(msg)
            setIsPlanning(false)
          },
        },
        0,
      )
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : 'Could not prepare paper plan')
      setIsPlanning(false)
    }
  }

  const handleGeneratePhaseB = async () => {
    if (!jobId || !checkpoint) return
    streamCleanupRef.current?.()
    setIsGenerating(true)
    setGenError(null)
    setPhaseBEvents([])
    advanceToStep(4)

    try {
      await startGeneratePhaseB(jobId, {
        outline: checkpoint.outline,
        citations: checkpoint.citations,
        images: checkpoint.images,
        cover: request.cover,
        formatting: request.formatting,
      })

      streamCleanupRef.current = subscribeToJobStream(
        jobId,
        {
          onProgress: (evt) => {
            if (evt.id) lastEventIdRef.current = Math.max(lastEventIdRef.current, evt.id)
            setPhaseBEvents((prev) => {
              if (evt.id && prev.some((p) => p.id === evt.id)) return prev
              return [...prev, evt]
            })
          },
          onPhaseBComplete: async (evt) => {
            if (evt.id) lastEventIdRef.current = Math.max(lastEventIdRef.current, evt.id)
            try {
              const fullJob = await getJobRecord(jobId)
              setJobRecord(fullJob)
            } catch (e) {
              setGenError(e instanceof Error ? e.message : 'Could not load finished paper')
            } finally {
              setIsGenerating(false)
            }
          },
          onError: (msg) => {
            setGenError(msg)
            setIsGenerating(false)
          },
        },
        lastEventIdRef.current,
      )
    } catch (err) {
      setGenError(err instanceof Error ? err.message : 'Could not build paper files')
      setIsGenerating(false)
    }
  }

  const handleStartOver = () => {
    streamCleanupRef.current?.()
    lastEventIdRef.current = 0
    setJobId(null)
    setCheckpoint(null)
    setJobRecord(null)
    setPhaseBEvents([])
    setPlanError(null)
    setGenError(null)
    setStep(1)
    setMaxVisitedStep(1)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div
      dir={lang === 'ar' ? 'rtl' : 'ltr'}
      className="relative min-h-screen overflow-x-clip bg-gradient-to-br from-teal-50/70 via-slate-50 to-sky-50/50 pb-16 transition-colors duration-300 dark:from-slate-950 dark:via-slate-950 dark:to-teal-950/35"
    >
      <ThreeBackdrop
        department={request.department}
        step={step}
        darkMode={darkMode}
        isBusy={isPlanning || isGenerating}
        enabled={enable3D}
      />

      <div className="relative z-10">
        <Header
          lang={lang}
          onToggleLang={() => setLang((l) => (l === 'en' ? 'ar' : 'en'))}
          darkMode={darkMode}
          onToggleDark={() => setDarkMode((d) => !d)}
          enable3D={enable3D}
          onToggle3D={() => setEnable3D((v) => !v)}
          health={health}
        />

        <Stepper
          currentStep={step}
          maxVisitedStep={maxVisitedStep}
          onStepSelect={(s) => {
            setStep(s)
            window.scrollTo({ top: 0, behavior: 'smooth' })
          }}
          lang={lang}
        />

        <main
          key={step}
          className={`perspective-1200 mx-auto mt-6 max-w-6xl px-4 sm:px-6 ${
            enable3D ? 'animate-step-3d-in' : 'animate-fade-up'
          }`}
        >
          {step === 1 && (
            <Step1TopicSpecs
              request={request}
              departments={departments}
              speciesOptions={speciesOptions}
              samplePrompts={samplePrompts}
              lang={lang}
              darkMode={darkMode}
              enable3D={enable3D}
              onChange={setRequest}
              onNext={() => advanceToStep(2)}
            />
          )}

          {step === 2 && (
            <Step2CoverFormat
              request={request}
              lang={lang}
              darkMode={darkMode}
              enable3D={enable3D}
              isPlanning={isPlanning}
              planStatusMsg={planStatusMsg}
              planProgress={planProgress}
              errorMsg={planError}
              onChange={setRequest}
              onBack={() => setStep(1)}
              onRunPhaseA={handleRunPhaseA}
            />
          )}

          {step === 3 && jobId && checkpoint && (
            <Step3ReviewCheckpoint
              jobId={jobId}
              checkpoint={checkpoint}
              lang={lang}
              enable3D={enable3D}
              isGenerating={isGenerating}
              errorMsg={genError}
              onChangeCheckpoint={setCheckpoint}
              onBack={() => setStep(2)}
              onGenerate={handleGeneratePhaseB}
            />
          )}

          {step === 4 && (
            <Step4BuildExport
              job={jobRecord}
              isGenerating={isGenerating}
              progressEvents={phaseBEvents}
              errorMsg={genError}
              lang={lang}
              onJobUpdated={setJobRecord}
              onStartOver={handleStartOver}
            />
          )}
        </main>
      </div>
    </div>
  )
}
