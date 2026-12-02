"""Extensible Veterinary Department Template Registry."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.models.schemas import DepartmentId


class SectionTemplateSpec(BaseModel):
    """Default section specification inside a veterinary department."""

    id: str
    title: str
    description: str
    weight: float = 1.0
    is_intro: bool = False
    is_principles: bool = False
    default_image_hint: str = ""


class AutoTableSpec(BaseModel):
    """Department-specific automatic comparison/summary table specification."""

    title_template: str
    placement_section_id: str
    suggested_columns: list[str] = Field(default_factory=list)
    guidance: str = ""


class DepartmentTemplate(BaseModel):
    """Full veterinary department specification."""

    id: str
    name_en: str
    name_ar: str
    cover_department_label: str
    short_description_en: str
    short_description_ar: str
    accent_hint: str
    default_sections: list[SectionTemplateSpec] = Field(default_factory=list)
    auto_table: AutoTableSpec
    scientific_writing_focus: str
    fallback_image_queries: list[str] = Field(default_factory=list)


class SamplePrompt(BaseModel):
    """Pre-built veterinary assignment prompt for quick testing in Step 1."""

    id: str
    title: str
    department: DepartmentId
    species: list[str]
    page_count: int = 8


SPECIES_OPTIONS: list[dict[str, str]] = [
    {"id": "Ruminants / Cattle", "label_en": "Ruminants / Cattle", "label_ar": "المجترات / الأبقار"},
    {"id": "Equine", "label_en": "Equine", "label_ar": "الخيول"},
    {"id": "Small Ruminants", "label_en": "Small Ruminants", "label_ar": "المجترات الصغيرة (الأغنام والماعز)"},
    {"id": "Small Animals", "label_en": "Small Animals", "label_ar": "الحيوانات الأليفة"},
    {"id": "Poultry", "label_en": "Poultry", "label_ar": "الدواجن"},
    {"id": "Multi-Species Comparison", "label_en": "Multi-Species Comparison", "label_ar": "مقارنة متعددة الأنواع"},
]


SAMPLE_PROMPTS: list[SamplePrompt] = [
    SamplePrompt(
        id="zoonotic_viral_meat",
        title="The Most Common Zoonotic Viral Diseases Related to Meat Inspection",
        department="meat_hygiene",
        species=["Ruminants / Cattle", "Small Ruminants", "Multi-Species Comparison"],
        page_count=8,
    ),
    SamplePrompt(
        id="progesterone_luteolysis",
        title="Comparative Maternal Recognition of Pregnancy and Progesterone Maintenance Across Domestic Species",
        department="theriogenology",
        species=["Ruminants / Cattle", "Equine", "Small Ruminants", "Small Animals", "Multi-Species Comparison"],
        page_count=8,
    ),
    SamplePrompt(
        id="fmd_differential",
        title="Foot-and-Mouth Disease in Ruminants: Pathogenesis, Differential Diagnosis, and Control Strategies",
        department="infectious_diseases",
        species=["Ruminants / Cattle", "Small Ruminants"],
        page_count=7,
    ),
    SamplePrompt(
        id="fasciolosis_pathology",
        title="Bovine and Ovine Fasciolosis: Parasite Life Cycle, Hepatic Histopathology, and Coprological Diagnosis",
        department="pathology_parasitology",
        species=["Ruminants / Cattle", "Small Ruminants", "Multi-Species Comparison"],
        page_count=8,
    ),
]


class DepartmentTemplateRegistry:
    """Central extensible registry for Faculty of Veterinary Medicine departments."""

    def __init__(self) -> None:
        self._templates: Dict[str, DepartmentTemplate] = {}
        self._register_defaults()

    def register(self, template: DepartmentTemplate) -> None:
        self._templates[template.id] = template

    def register_from_json(self, json_path: Path) -> None:
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        items = payload if isinstance(payload, list) else [payload]
        for item in items:
            self.register(DepartmentTemplate.model_validate(item))

    def get(self, department_id: str) -> DepartmentTemplate:
        if department_id not in self._templates:
            raise KeyError(f"Unknown veterinary department: {department_id}")
        return self._templates[department_id]

    def list_all(self) -> List[DepartmentTemplate]:
        return list(self._templates.values())

    def _register_defaults(self) -> None:
        self.register(
            DepartmentTemplate(
                id="meat_hygiene",
                name_en="Meat Hygiene & Control",
                name_ar="صحة ورقابة اللحوم",
                cover_department_label="Department of Food Hygiene and Control",
                short_description_en="Covers live-animal checks, carcass inspection, foodborne hazards, and condemnation decisions.",
                short_description_ar="الفحص قبل وبعد الذبح، الأمراض المشتركة، وقرارات الإعدام الكلي والجزئي للذبائح.",
                accent_hint="abattoir-hygiene",
                default_sections=[
                    SectionTemplateSpec(
                        id="introduction",
                        title="Introduction",
                        description="Scope, veterinary food safety importance, and relevance to abattoir meat inspection.",
                        weight=0.85,
                        is_intro=True,
                        default_image_hint="abattoir meat inspection veterinary carcass",
                    ),
                    SectionTemplateSpec(
                        id="principles",
                        title="Principles of Meat Inspection",
                        description="Core regulatory principles (FAO/WHO Codex, WOAH), inspection sequence, and hygiene checkpoints.",
                        weight=0.95,
                        is_principles=True,
                        default_image_hint="beef carcass inspection lymph nodes abattoir",
                    ),
                    SectionTemplateSpec(
                        id="etiology_zoonosis",
                        title="Etiology & Zoonotic Transmission",
                        description="Causative agents, reservoir hosts, occupational exposure routes for abattoir workers, and foodborne transmission.",
                        weight=1.15,
                        default_image_hint="Rift Valley fever virus electron microscopy OR zoonotic transmission",
                    ),
                    SectionTemplateSpec(
                        id="ante_mortem",
                        title="Ante-mortem Findings",
                        description="Clinical signs detectable during lairage inspection, fever/vesicular/neurological indicators, and suspect animal segregation.",
                        weight=1.0,
                        default_image_hint="cattle vesicular lesion mouth foot and mouth disease",
                    ),
                    SectionTemplateSpec(
                        id="post_mortem",
                        title="Post-mortem Gross Lesions",
                        description="Organ-by-organ inspection findings (lymph nodes, liver, lungs, spleen, heart, musculature) and pathognomonic gross lesions.",
                        weight=1.25,
                        default_image_hint="bovine liver hepatic necrosis lesion gross pathology",
                    ),
                    SectionTemplateSpec(
                        id="carcass_judgment",
                        title="Carcass Judgment (Total vs. Partial Condemnation)",
                        description="Decision criteria for total condemnation, partial trimming/condemnation, conditional heat treatment, or release.",
                        weight=1.1,
                        default_image_hint="bovine lung granuloma tuberculosis meat inspection",
                    ),
                    SectionTemplateSpec(
                        id="public_health",
                        title="Public Health Significance",
                        description="One Health implications, occupational biosecurity (PPE, disinfection), and consumer risk mitigation.",
                        weight=0.9,
                        default_image_hint="biosafety slaughterhouse PPE decontamination",
                    ),
                ],
                auto_table=AutoTableSpec(
                    title_template="Carcass Judgment & Condemnation Matrix",
                    placement_section_id="carcass_judgment",
                    suggested_columns=[
                        "Pathogen / Condition",
                        "Target Species",
                        "Key Ante-mortem & Post-mortem Lesions",
                        "Carcass Judgment (Total vs. Partial)",
                        "Public Health & Abattoir Biosecurity Action",
                    ],
                    guidance="Summarize major conditions/pathogens covered in the topic with clear total vs. partial condemnation rules and organ disposition.",
                ),
                scientific_writing_focus=(
                    "Emphasize veterinary meat inspection protocols, lymph node palpation/incision rules, "
                    "differential gross pathology, Codex Alimentarius / WOAH condemnation principles, "
                    "and occupational zoonotic biosafety for meat inspectors and veterinarians."
                ),
                fallback_image_queries=[
                    "foot and mouth disease cattle lesion",
                    "bovine liver gross pathology lesion",
                    "Rift Valley fever virus",
                    "bovine tuberculosis granuloma lung",
                ],
            )
        )

        self.register(
            DepartmentTemplate(
                id="theriogenology",
                name_en="Theriogenology (Obstetrics & Reproduction)",
                name_ar="التوليد والتناسل البيطري",
                cover_department_label="Department of Theriogenology",
                short_description_en="Covers reproductive hormones, pregnancy maintenance, species comparisons, and fertility disorders.",
                short_description_ar="فسيولوجيا التناسل والهرمونات، مقارنة الأنواع الحيوانية، واضطرابات الخصوبة والولادة.",
                accent_hint="reproduction",
                default_sections=[
                    SectionTemplateSpec(
                        id="introduction",
                        title="Introduction",
                        description="Overview of reproductive physiology, clinical significance, and species comparative context.",
                        weight=0.85,
                        is_intro=True,
                        default_image_hint="bovine ovary corpus luteum reproductive anatomy",
                    ),
                    SectionTemplateSpec(
                        id="endocrine_regulation",
                        title="Endocrine & Hormonal Regulation",
                        description="Hypothalamic-pituitary-gonadal axis (GnRH, FSH, LH), follicular waves, luteogenesis, progesterone and PGF2alpha dynamics.",
                        weight=1.15,
                        default_image_hint="bovine uterus ovary reproductive tract anatomy",
                    ),
                    SectionTemplateSpec(
                        id="maternal_recognition",
                        title="Maternal Recognition & Maintenance",
                        description="Species-specific embryonic signals (IFN-tau, estrogens, conceptus mobility), luteal rescue, and placental steroidogenesis.",
                        weight=1.15,
                        default_image_hint="equine bovine placenta cotyledonary villi histology",
                    ),
                    SectionTemplateSpec(
                        id="species_differences",
                        title="Species-Specific Differences",
                        description="Comparative reproductive anatomy, gestation length, placentation classification, primary progesterone source, and cycle duration.",
                        weight=1.2,
                        default_image_hint="placenta cow sheep mare comparative anatomy",
                    ),
                    SectionTemplateSpec(
                        id="clinical_disorders",
                        title="Clinical & Reproductive Disorders",
                        description="Pathophysiology, ultrasonographic/hormonal diagnosis, and obstetric/therapeutic management of common disorders.",
                        weight=1.15,
                        default_image_hint="bovine ultrasound corpus luteum follicle",
                    ),
                ],
                auto_table=AutoTableSpec(
                    title_template="Multi-Species Reproductive & Hormonal Comparison Table",
                    placement_section_id="species_differences",
                    suggested_columns=[
                        "Reproductive Parameter",
                        "Cattle (Bovine)",
                        "Small Ruminants (Ovine/Caprine)",
                        "Mare (Equine)",
                        "Small Animals (Canine/Feline)",
                    ],
                    guidance="Tailor columns to the student's selected species; always include gestation length, estrous cycle length, primary progesterone source, maternal recognition signal, and placentation type.",
                ),
                scientific_writing_focus=(
                    "Use precise veterinary reproductive endocrinology terminology (GnRH, LH surge, CL, PGF2alpha, "
                    "interferon-tau, placentome, epitheliochorial/syndesmochorial/endotheliochorial placentation, "
                    "transrectal ultrasonography, and clinical obstetrical interventions)."
                ),
                fallback_image_queries=[
                    "bovine ovary corpus luteum",
                    "placenta histology veterinary",
                    "canine uterus pyometra",
                    "bovine fetus placenta cotyledon",
                ],
            )
        )

        self.register(
            DepartmentTemplate(
                id="infectious_diseases",
                name_en="Infectious Diseases & Internal Medicine",
                name_ar="الأمراض المعدية والطب الباطني",
                cover_department_label="Department of Animal Medicine & Infectious Diseases",
                short_description_en="Covers disease causes, spread, clinical signs, look-alike conditions, lab tests, and vaccination.",
                short_description_ar="المسببات الميكروبية والوبائيات، التطور المرضي، التشخيص التفريقي، والعلاج والتحصين.",
                accent_hint="clinical-medicine",
                default_sections=[
                    SectionTemplateSpec(
                        id="introduction",
                        title="Introduction",
                        description="Historical and economic burden, susceptible animal populations, and OIE/WOAH notifiable status.",
                        weight=0.85,
                        is_intro=True,
                        default_image_hint="foot and mouth disease virus capsid OR infectious bovine",
                    ),
                    SectionTemplateSpec(
                        id="causative_epidemiology",
                        title="Causative Agent & Epidemiology",
                        description="Taxonomy, virulence factors, environmental stability, host range, morbidity/mortality rates, and transmission dynamics.",
                        weight=1.1,
                        default_image_hint="electron micrograph virus veterinary pathogen",
                    ),
                    SectionTemplateSpec(
                        id="pathogenesis_clinical",
                        title="Pathogenesis & Clinical Signs",
                        description="Entry portals, viremia/bacteremia, target organ tropism, immune evasion, acute vs. chronic clinical presentations.",
                        weight=1.2,
                        default_image_hint="cattle oral mucosal lesion clinical sign",
                    ),
                    SectionTemplateSpec(
                        id="differential_diagnosis",
                        title="Differential Diagnosis",
                        description="Systematic clinical and necropsy differentiation from look-alike viral, bacterial, and toxic syndromes.",
                        weight=1.1,
                        default_image_hint="bovine mucosal disease lesion",
                    ),
                    SectionTemplateSpec(
                        id="diagnosis_prevention",
                        title="Diagnosis, Treatment & Prevention",
                        description="Sample collection, RT-PCR/ELISA/culture assays, supportive therapy, antimicrobial stewardship, vaccination schedules, and biosecurity.",
                        weight=1.2,
                        default_image_hint="veterinary ELISA PCR laboratory diagnosis",
                    ),
                ],
                auto_table=AutoTableSpec(
                    title_template="Differential Diagnosis & Vaccination/Control Summary Table",
                    placement_section_id="differential_diagnosis",
                    suggested_columns=[
                        "Condition / Pathogen",
                        "Primary Species Affected",
                        "Distinguishing Clinical & Lesion Features",
                        "Gold-Standard Diagnostic Test",
                        "Vaccination & Herd Biosecurity Control",
                    ],
                    guidance="Contrast the focal disease against 3-4 clinically overlapping differential diagnoses with diagnostic tests and control measures.",
                ),
                scientific_writing_focus=(
                    "Maintain clinical internal medicine precision covering incubation periods, hematological/biochemical changes, "
                    "pathognomonic signs, WOAH terrestrial diagnostic standards, supportive fluid/NSAID therapy, "
                    "and herd-level immunization/quarantine programs."
                ),
                fallback_image_queries=[
                    "foot and mouth disease cattle",
                    "lumpy skin disease cattle",
                    "rabies Negri body histopathology",
                    "bovine viral diarrhea mucosal lesion",
                ],
            )
        )

        self.register(
            DepartmentTemplate(
                id="pathology_parasitology",
                name_en="Pathology & Parasitology",
                name_ar="الباثولوجيا والطفيليات",
                cover_department_label="Department of Pathology and Parasitology",
                short_description_en="Covers parasite life cycles, visible organ lesions, tissue microscopy, and lab diagnosis.",
                short_description_ar="دورة الحياة والمورفولوجي، الآفات العيانية والمجهرية، والتشخيص المعملي والمكافحة.",
                accent_hint="microscopy",
                default_sections=[
                    SectionTemplateSpec(
                        id="introduction",
                        title="Introduction",
                        description="Taxonomic classification, economic and clinical relevance across target veterinary hosts.",
                        weight=0.85,
                        is_intro=True,
                        default_image_hint="Fasciola hepatica adult trematode",
                    ),
                    SectionTemplateSpec(
                        id="morphology_lifecycle",
                        title="Morphology & Life Cycle",
                        description="Diagnostic morphological features (adults, ova/oocysts, larval stages), intermediate/paratenic hosts, and prepatent period.",
                        weight=1.15,
                        default_image_hint="Fasciola hepatica life cycle diagram",
                    ),
                    SectionTemplateSpec(
                        id="gross_pathology",
                        title="Macroscopic (Gross) Pathology",
                        description="Organ distribution, size/color/consistency changes, migratory tracts, fibrosis, calcification, and exudates.",
                        weight=1.15,
                        default_image_hint="fascioliasis bovine liver bile duct gross pathology",
                    ),
                    SectionTemplateSpec(
                        id="histopathology",
                        title="Histopathology",
                        description="Microscopic cellular reactions (H&E staining), eosinophilic infiltrates, granuloma architecture, hyperplasia, and necrosis.",
                        weight=1.1,
                        default_image_hint="Fasciola hepatica liver histopathology H&E",
                    ),
                    SectionTemplateSpec(
                        id="lab_diagnosis_control",
                        title="Laboratory Diagnosis & Control Measures",
                        description="Flotation/sedimentation/Baermann coprological techniques, serology/PCR, targeted chemotherapy, and intermediate host control.",
                        weight=1.15,
                        default_image_hint="parasite egg microscopy sedimentation",
                    ),
                ],
                auto_table=AutoTableSpec(
                    title_template="Infective Stage, Intermediate Host & Diagnostic Method Summary Table",
                    placement_section_id="lab_diagnosis_control",
                    suggested_columns=[
                        "Parasite / Pathological Agent",
                        "Definitive Host(s)",
                        "Intermediate Host / Vector",
                        "Infective Stage & Prepatent Period",
                        "Key Lesion & Confirmatory Diagnostic Method",
                    ],
                    guidance="Summarize parasite/lesion stages, hosts, infective forms, microscopic hallmarks, and specific diagnostic/therapeutic protocols.",
                ),
                scientific_writing_focus=(
                    "Use accurate parasitological and histopathologic terminology (miracidium, metacercaria, prepatent period, "
                    "H&E staining, bile duct hyperplasia, periportal fibrosis, eosinophilic infiltration, fecal sedimentation/flotation, "
                    "and anthelmintic resistance stewardship)."
                ),
                fallback_image_queries=[
                    "Fasciola hepatica",
                    "Fasciola hepatica life cycle",
                    "liver histopathology inflammation",
                    "helminth egg microscopy",
                ],
            )
        )


department_registry = DepartmentTemplateRegistry()
