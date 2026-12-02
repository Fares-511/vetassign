# VetAssign AI

**VetAssign AI** is a specialized academic assignment generation web application built exclusively for **Faculty of Veterinary Medicine** students. Unlike generic chatbots, it orchestrates a stateful **LangGraph** multi-agent pipeline with live biomedical APIs to produce print-ready, academically formatted **`.docx` (Word)** and **`.pdf`** assignments.

## Key Features
- **100% Free Cloud AI Stack (No Local LLMs):**
  - Primary LLM: Google Gemini Free Tier (`gemini-2.5-flash` via `langchain-google-genai`).
  - Automatic Fallback: Groq Cloud Free Tier (`llama-3.3-70b-versatile` via `langchain-groq`).
  - Exponential backoff retry (`tenacity`) + automatic cross-provider failover on free-tier rate limits.
- **Verified Literature (Zero Hallucinated Citations):**
  - Live concurrent searches against **NCBI PubMed E-utilities** (`esearch` + `efetch`) and **Europe PMC REST API**.
  - Interactive citation inclusion/exclusion and three deterministic citation modes:
    - `References Page Only — No In-Text Citations`
    - `APA (Author, Year) + References List`
    - `Vancouver [1] Numbered + References List`
- **Real Scientific Images (No AI-Generated Medical Images):**
  - Live searches against **NLM Open-i** and **Wikimedia Commons Action API**.
  - Validated and normalized via `Pillow` with backup candidate cycling (**Swap Image**) and custom search support.
- **4 Extensible Veterinary Department Templates:**
  1. `Meat Hygiene & Control` (+ Carcass Judgment & Condemnation Matrix)
  2. `Theriogenology (Obstetrics & Reproduction)` (+ Multi-Species Reproductive/Hormonal Table)
  3. `Infectious Diseases & Internal Medicine` (+ Differential Diagnosis & Vaccination Summary Table)
  4. `Pathology & Parasitology` (+ Infective Stage, Intermediate Host & Diagnostic Table)
- **Strict Academic Word & PDF Formatting Engine:**
  - `Times New Roman` 12pt justified text, configurable `1.15` / `1.5` line spacing, 1-inch margins, centered page numbers starting on page 2 (`different_first_page_header_footer = True`).
  - 3 selectable university cover page templates (`classic_formal`, `modern_bordered`, `clean_minimal`) + optional university logo upload.
  - Smart page-break controls (cover page break, optional dedicated pages for `Introduction` & `Principles`, pre-`References` page break, zero blank pages).
  - Table header repetition (`<w:tblHeader/>`) and unbreakable image-caption pairs (`keep_with_next = True`).

---

## Directory Structure

```text
├── .env.example
├── .gitignore
├── README.md
├── output/
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/routes.py
│   │   ├── agents/
│   │   │   ├── state.py
│   │   │   ├── phase_a_graph.py
│   │   │   ├── phase_b_graph.py
│   │   │   └── runner.py
│   │   ├── db/repository.py
│   │   ├── domain/departments.py
│   │   ├── models/schemas.py
│   │   └── services/
│   │       ├── citation_formatter.py
│   │       ├── document_builder.py
│   │       ├── event_bus.py
│   │       ├── image_client.py
│   │       ├── llm_factory.py
│   │       ├── pdf_builder.py
│   │       └── pubmed_client.py
│   └── tests/test_e2e_sample.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── tsconfig.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── index.css
        ├── api/client.ts
        ├── i18n/translations.ts
        ├── types/assignment.ts
        └── components/
            ├── CoverTemplatePreview.tsx
            ├── Header.tsx
            ├── Step1TopicSpecs.tsx
            ├── Step2CoverFormat.tsx
            ├── Step3ReviewCheckpoint.tsx
            ├── Step4BuildExport.tsx
            └── Stepper.tsx
```

---

## Free API Setup (Required Before Generating Assignments)

1. Copy `.env.example` to `backend/.env`:
   ```bash
   cp .env.example backend/.env
   ```
2. Obtain at least one free cloud LLM API key (recommended: configure **both** for seamless fallback):
   - **Google Gemini Free Tier:** Create a free key at [Google AI Studio](https://aistudio.google.com/apikey) and set `GEMINI_API_KEY=...`.
   - **Groq Cloud Free Tier:** Create a free key at [Groq Console](https://console.groq.com/keys) and set `GROQ_API_KEY=...`.
3. Set `NCBI_EMAIL=your.email@university.edu` for PubMed E-utilities etiquette (no API key required).

---

## Running Locally

### Windows (PowerShell)

1. **Backend:**
   ```powershell
   cd "d:\D\Assignment project\backend"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend (new terminal):**
   ```powershell
   cd "d:\D\Assignment project\frontend"
   npm.cmd install
   npm.cmd run dev
   ```
   *(Using `npm.cmd` avoids PowerShell execution-policy blocks on `npm.ps1`.)*
   Open http://localhost:5173 in your browser.

### Linux / macOS

1. **Backend:**
   ```bash
   cd backend
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

---

## End-to-End CLI Verification

Run the standalone verification script (fetches live PubMed/Europe PMC citations and live Open-i/Wikimedia images, executes Phase A & Phase B, validates Word/PDF structure, and writes sample outputs into `output/`):

```powershell
cd "d:\D\Assignment project\backend"
.\.venv\Scripts\python.exe tests\test_e2e_sample.py
```

If `GEMINI_API_KEY` / `GROQ_API_KEY` are not yet set in `backend/.env`, `test_e2e_sample.py` automatically runs a test-only deterministic prose synthesizer (`--mock-llm`) while still hitting live PubMed, Europe PMC, Open-i, and Wikimedia Commons APIs and executing the full LangGraph and document engines.
