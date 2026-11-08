"""Append-only schema migrations. Published migration numbers must never be reused."""

APPLICATION_ID = 0x53414744  # SAGD, independent of the surrogate catalog
SCHEMA_VERSION = 2

MIGRATIONS = {1: (
    """CREATE TABLE peptides (
        peptide_id INTEGER PRIMARY KEY, sequence TEXT NOT NULL UNIQUE
        CHECK(length(sequence)>=2 AND sequence NOT GLOB '*[^ACDEFGHIKLMNPQRSTVWY]*'),
        length INTEGER NOT NULL CHECK(length=length(sequence)), created_at TEXT NOT NULL)""",
    """CREATE TABLE docking_protocols (
        protocol_id INTEGER PRIMARY KEY, protocol_fingerprint TEXT NOT NULL,
        scope TEXT NOT NULL, method TEXT NOT NULL, scoring_function TEXT NOT NULL,
        target_name TEXT NOT NULL, verification_status TEXT NOT NULL
        CHECK(verification_status IN ('VERIFIED','UNVERIFIED')),
        parameters_json TEXT NOT NULL, created_at TEXT NOT NULL,
        UNIQUE(protocol_fingerprint,scope))""",
    """CREATE TABLE docking_jobs (
        job_id INTEGER PRIMARY KEY, external_job_id TEXT NOT NULL,
        protocol_id INTEGER NOT NULL REFERENCES docking_protocols,
        source_method TEXT NOT NULL, scope TEXT NOT NULL,
        submitted_at TEXT, completed_at TEXT, status TEXT NOT NULL
        CHECK(status IN ('PLANNED','SUBMITTED','COMPLETED','FAILED','REVIEW_REQUIRED')),
        created_at TEXT NOT NULL, UNIQUE(source_method,external_job_id,scope),
        UNIQUE(job_id,protocol_id))""",
    """CREATE TABLE docking_evaluations (
        evaluation_id INTEGER PRIMARY KEY, peptide_id INTEGER NOT NULL REFERENCES peptides,
        protocol_id INTEGER NOT NULL REFERENCES docking_protocols,
        job_id INTEGER NOT NULL, reference_score REAL NOT NULL
        CHECK(reference_score BETWEEN -1.7976931348623157e308 AND 1.7976931348623157e308),
        reference_rank INTEGER NOT NULL CHECK(reference_rank=1),
        n_poses INTEGER NOT NULL CHECK(n_poses BETWEEN 1 AND 100),
        content_sha256 TEXT NOT NULL, created_at TEXT NOT NULL,
        UNIQUE(peptide_id,job_id), UNIQUE(evaluation_id,peptide_id,protocol_id),
        FOREIGN KEY(job_id,protocol_id) REFERENCES docking_jobs(job_id,protocol_id))""",
    """CREATE TABLE docking_poses (
        pose_id INTEGER PRIMARY KEY, evaluation_id INTEGER NOT NULL REFERENCES docking_evaluations,
        rank INTEGER NOT NULL CHECK(typeof(rank)='integer' AND rank BETWEEN 1 AND 100),
        docking_score REAL NOT NULL
        CHECK(docking_score BETWEEN -1.7976931348623157e308 AND 1.7976931348623157e308),
        ligand_file TEXT NOT NULL, data_json TEXT NOT NULL, UNIQUE(evaluation_id,rank))""",
    """CREATE TABLE import_history (
        import_id INTEGER PRIMARY KEY, protocol_id INTEGER REFERENCES docking_protocols,
        source_filename TEXT NOT NULL, source_sha256 TEXT NOT NULL, imported_at TEXT NOT NULL,
        import_status TEXT NOT NULL CHECK(import_status IN ('IMPORTED','DUPLICATE','FAILED')),
        n_new_peptides INTEGER NOT NULL, n_new_evaluations INTEGER NOT NULL,
        n_new_poses INTEGER NOT NULL, n_existing_records INTEGER NOT NULL,
        details_json TEXT NOT NULL)""",
    """CREATE TABLE evaluation_sources (
        evaluation_id INTEGER NOT NULL REFERENCES docking_evaluations,
        import_id INTEGER NOT NULL REFERENCES import_history,
        PRIMARY KEY(evaluation_id,import_id))""",
    """CREATE TABLE reference_selections (
        peptide_id INTEGER NOT NULL, protocol_id INTEGER NOT NULL,
        evaluation_id INTEGER NOT NULL, reason TEXT NOT NULL, selected_at TEXT NOT NULL,
        PRIMARY KEY(peptide_id,protocol_id),
        FOREIGN KEY(evaluation_id,peptide_id,protocol_id)
        REFERENCES docking_evaluations(evaluation_id,peptide_id,protocol_id))""",
    """CREATE TABLE reference_history (
        selection_id INTEGER PRIMARY KEY, evaluation_id INTEGER NOT NULL REFERENCES docking_evaluations,
        reason TEXT NOT NULL, selected_at TEXT NOT NULL)""",
    """CREATE TABLE candidate_origins (
        origin_id INTEGER PRIMARY KEY, peptide_id INTEGER NOT NULL REFERENCES peptides,
        experiment_id TEXT NOT NULL, experiment_path TEXT NOT NULL,
        experiment_sha256 TEXT NOT NULL, source_sha256 TEXT NOT NULL,
        model_id TEXT NOT NULL, representation TEXT NOT NULL,
        rank INTEGER NOT NULL CHECK(rank BETWEEN 1 AND 10), predicted_score REAL NOT NULL
        CHECK(predicted_score BETWEEN -1.7976931348623157e308 AND 1.7976931348623157e308),
        selected_at TEXT NOT NULL,
        UNIQUE(peptide_id,experiment_sha256,source_sha256,model_id))""",
    """CREATE TABLE submissions (
        submission_id INTEGER PRIMARY KEY, peptide_id INTEGER NOT NULL REFERENCES peptides,
        protocol_id INTEGER NOT NULL REFERENCES docking_protocols,
        job_id INTEGER, campaign_id TEXT NOT NULL, status TEXT NOT NULL
        CHECK(status IN ('PLANNED','SUBMITTED','COMPLETED','FAILED','REVIEW_REQUIRED')),
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        FOREIGN KEY(job_id,protocol_id) REFERENCES docking_jobs(job_id,protocol_id))""",
    """CREATE TABLE submission_history (
        event_id INTEGER PRIMARY KEY, submission_id INTEGER NOT NULL REFERENCES submissions,
        status TEXT NOT NULL, reason TEXT NOT NULL, recorded_at TEXT NOT NULL)""",
    "CREATE INDEX evaluations_protocol ON docking_evaluations(protocol_id,peptide_id)",
    "CREATE INDEX evaluations_job ON docking_evaluations(job_id)",
    "CREATE INDEX submissions_status ON submissions(protocol_id,peptide_id,status)",
    "CREATE INDEX imports_hash ON import_history(source_sha256,import_status)",
    "CREATE INDEX origins_experiment ON candidate_origins(experiment_id,model_id)",
)}

# v1 is immutable. Rebuild only the peptide table with foreign keys temporarily
# disabled by the migration runner, preserving primary keys and all dependents.
MIGRATIONS[2] = (
    """CREATE TABLE peptides_v2 (
        peptide_id INTEGER PRIMARY KEY, sequence TEXT NOT NULL UNIQUE
        CHECK(length(sequence)>=1 AND sequence NOT GLOB '*[^ACDEFGHIKLMNPQRSTVWY]*'),
        length INTEGER NOT NULL CHECK(length=length(sequence)), created_at TEXT NOT NULL)""",
    'INSERT INTO peptides_v2 SELECT * FROM peptides',
    'DROP TABLE peptides',
    'ALTER TABLE peptides_v2 RENAME TO peptides',
)
