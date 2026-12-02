export type DepartmentId =
  | 'meat_hygiene'
  | 'theriogenology'
  | 'infectious_diseases'
  | 'pathology_parasitology'

export type CoverTemplateId = 'classic_formal' | 'modern_bordered' | 'clean_minimal'

export type CitationMode = 'references_only' | 'apa_in_text' | 'vancouver_in_text'

export type JobStatus =
  | 'pending'
  | 'planning'
  | 'awaiting_review'
  | 'generating'
  | 'completed'
  | 'failed'

export interface CoverPageConfig {
  university_name: string
  faculty_name: string
  department_name: string
  supervisor_name: string
  student_name: string
  academic_year: string
  section_program: string
  submission_date: string
  template: CoverTemplateId
  logo_id: string | null
}

export interface FormattingConfig {
  line_spacing: 1.15 | 1.5
  separate_intro_principles_pages: boolean
  citation_mode: CitationMode
  num_images: number
}

export interface AssignmentRequest {
  title: string
  department: DepartmentId
  species: string[]
  page_count: number
  cover: CoverPageConfig
  formatting: FormattingConfig
}

export interface OutlineSection {
  id: string
  title: string
  description: string
  target_words: number
  image_query?: string | null
  is_intro: boolean
  is_principles: boolean
}

export interface Citation {
  id: string
  index: number
  pmid?: string | null
  doi?: string | null
  title: string
  authors: string[]
  journal: string
  year?: number | null
  volume: string
  issue: string
  pages: string
  abstract: string
  url: string
  source: 'pubmed' | 'europe_pmc'
  selected: boolean
}

export interface ImageCandidate {
  id: string
  url: string
  thumb_url: string
  local_path?: string | null
  public_url?: string | null
  title: string
  original_caption: string
  source: 'open_i' | 'wikimedia'
  attribution: string
  license: string
  width: number
  height: number
  pmid?: string | null
}

export interface CuratedImage {
  id: string
  section_id: string
  figure_number: number
  caption: string
  selected: ImageCandidate
  backups: ImageCandidate[]
  included: boolean
}

export interface ComparisonTable {
  id: string
  title: string
  placement_section_id: string
  headers: string[]
  rows: string[][]
  footnote?: string | null
}

export interface GeneratedSubsection {
  heading: string
  paragraphs: string[]
}

export interface GeneratedSection {
  id: string
  title: string
  paragraphs: string[]
  subsections: GeneratedSubsection[]
  word_count: number
  is_intro: boolean
  is_principles: boolean
}

export interface PhaseACheckpoint {
  outline: OutlineSection[]
  pubmed_queries: string[]
  citations: Citation[]
  images: CuratedImage[]
  global_image_pool: ImageCandidate[]
}

export interface JobRecord {
  job_id: string
  status: JobStatus
  request: AssignmentRequest
  checkpoint?: PhaseACheckpoint | null
  sections: GeneratedSection[]
  tables: ComparisonTable[]
  formatted_references: string[]
  docx_path?: string | null
  pdf_path?: string | null
  pdf_engine_used?: string | null
  error_message?: string | null
  created_at: string
  updated_at: string
}

export interface DepartmentTemplate {
  id: DepartmentId
  name_en: string
  name_ar: string
  cover_department_label: string
  short_description_en: string
  short_description_ar: string
  auto_table: {
    title_template: string
    placement_section_id: string
    suggested_columns: string[]
  }
}

export interface SpeciesOption {
  id: string
  label_en: string
  label_ar: string
}

export interface SamplePrompt {
  id: string
  title: string
  department: DepartmentId
  species: string[]
  page_count: number
}

export interface HealthStatus {
  status: string
  llm_provider: string
  configured_providers: string[]
  has_cloud_llm_key: boolean
  pdf_engine_setting: string
}

export interface SSEProgressEvent {
  id?: number
  job_id: string
  event_type: string
  stage: string
  message: string
  progress: number
  data?: Record<string, unknown>
}
