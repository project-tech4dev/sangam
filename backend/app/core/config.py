"""Typed application settings loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from psycopg.conninfo import conninfo_to_dict
from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "provider:model_name", resolved via langchain init_chat_model. Blank or unset always means the default
    # here. Three tiers, by how hard the work is:
    # MODEL reasons (Ask Sangam, the Import supervisor), so it is the strongest.
    model: str = "anthropic:claude-opus-5-5"

    # The entity-researcher: long pages and evidence judgements, up to MAX_PARALLEL_RESEARCH at once,
    # so most of an import's tokens.
    research_model: str = "anthropic:claude-sonnet-5-5"

    # Work that needs no reasoning: a fixed record from one article, the catalog-writer (two tools, a
    # report) and the workbook-reader (one tool, a list of names).
    utility_model: str = "anthropic:claude-haiku-5-5"
    # The endpoint a "compat:<model>" spec calls, e.g. RESEARCH_MODEL=compat:deepseek-v4.1-flash-fast-fp4.
    compat_base_url: str = ""
    compat_api_key: str = ""

    # Local only: also accept `Authorization: Bearer dev` as the seeded dev user. Never set when deployed.
    dev_auth: bool = False
    # Local only: the dev user (staff) may exist at all. Without it, sign-in off or DEV_AUTH refuses to boot.
    allow_dev_user: bool = False

    # Postgres connection string; holds app data AND LangGraph checkpoints.
    database_url: str = "postgresql://sangam:sangam@localhost:5433/sangam"

    # Knowledge graph (Graphiti + Neo4j). Graph features activate only when NEO4J_URI is set AND an OpenAI
    # key exists (Graphiti's extraction and embeddings default to OpenAI; Anthropic has no embedding.
    neo4j_uri: str = ""
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""
    openai_api_key: str = ""

    # Langfuse tracing (agent runs → traces/generations/costs). Enabled only
    # when both keys are set; the SDK reads LANGFUSE_* from the environment.
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Where Import's research tools save the files they fetch.
    downloads_dir: str = "/tmp/sangam-downloads"
    # The funder pool worker claims nothing while less than this is free where downloads are written.
    pool_min_free_disk_mb: int = 2048
    # Each pool tick deletes downloads older than this; at least a run's 30 min cap, so none is still being read.
    downloads_max_age_min: int = Field(60, ge=30)

    # Supabase Storage: the provenance archive for fetched documents and the
    # Doc Vault for org uploads. The service-role key bypasses RLS, so it never
    # reaches the browser. Both empty = archiving is skipped and the upload
    # routes return 503; nothing else changes.
    # supabase_url also turns auth on: set, requests must carry a Supabase
    # access token; empty keeps the single seeded dev user.
    supabase_url: str = ""
    supabase_service_key: str = ""
    # Appended to every bucket name on the wire (`-local` → org-vault-local), so a local backend's files stay
    # out of the deployed buckets. Rows keep the plain name; ignored on the Storage project's own database.
    storage_bucket_suffix: str = ""

    # Optional tool integrations — all disabled when empty.
    tavily_api_key: str = ""

    # Media & Signals (features-plans/signals/…, D5). The bars decide what is listed and what is public; they live
    # here, never on a screen. Costs are per Tavily advanced search and per Haiku classification.
    news_listed_match: float = 0.6
    news_listed_confidence: float = 0.8
    news_public_match: float = 0.7
    news_public_confidence: float = 0.9
    news_negative_match: float = 0.9
    news_negative_confidence: float = 0.95
    news_topic_match: float = 0.75
    news_search_cost_usd: float = 0.016
    news_classify_cost_usd: float = 0.004
    news_links_per_search: int = 10  # the 11 Oct trial: about 1,020 classifications from 110 searches
    news_parallel_searches: int = 4
    news_parallel_classify: int = 8
    news_max_classify: int = 2000  # per run; the rest wait for the next run
    # The verifier re-reads borderline matches before they are stored. 0 checks means off; 40 is the planned value.
    news_verify_max: int = 0
    news_verify_low: float = 0.35  # below this a match is plainly someone else, not worth a read
    news_parallel_verify: int = 2
    news_verify_seconds: int = 600  # per run, so a pull still ends inside the 1800 s function limit
    news_verify_page_limit: int = 3
    news_verify_call_limit: int = 8
    news_verify_cost_usd: float = 0.08

    # Text-to-SQL tool (db_query). See docs/SQL_AGENT.md. sql_reader_role is the NOLOGIN role the query runs
    # as via SET LOCAL ROLE; empty disables that guard and leaves only the validator and the read-only.
    sql_timeout_ms: int = 5_000
    sql_max_rows: int = 50
    # A cheap second opinion on each SQL answer (grain, filters, false zeros, numbers). `off` disables it;
    # it is a real extra model call per SQL turn, so it runs on the cheapest tier.
    sql_audit_model: str = "anthropic:claude-haiku-5-5"
    # make source-check: decides whether a changed page matters. It reads only the diff, once per changed page.
    # Blank follows UTILITY_MODEL, so a deployment that moved its tiers to compat: needs no new variable.
    source_check_judge_model: str = ""
    # make source-check: picks which off-site search results could fill an open gap. Its own setting, so tuning
    # the judge never changes the picker. Blank follows UTILITY_MODEL too.
    source_check_gap_model: str = ""
    # Scores each saved research's quality to Langfuse, never retrying it. Blank follows UTILITY_MODEL; `off` disables.
    research_judge_model: str = ""
    # Decides whether research whose name is close to a stored funder or NGO is the same one, before an automatic
    # save. Blank follows RESEARCH_MODEL; `off` holds every close name for a person.
    identity_model: str = ""
    # Words a brief's executive summary from its fact sheet, once per changed sheet. Blank follows UTILITY_MODEL;
    # `off` writes template sentences with no model call.
    brief_summary_model: str = ""
    # Transcribes scanned PDF pages a researcher asks for. Blank follows RESEARCH_MODEL; `off` or a compat: tier disables.
    ocr_model: str = ""
    # Newly transcribed pages per researcher run; pages kept from an earlier run are free.
    ocr_max_pages: int = 30

    # Graph steps per turn, not tool calls: every middleware hook is its own node, so one model-then-tool
    # cycle costs several. Bound in build_agent(); LangGraph's own default is 25, which a SQL turn exceeds.
    # Each subagent gets its OWN budget of this many steps — the counter is per graph invocation, not
    # shared with the parent, so launching more researchers does not eat the supervisor's steps.
    recursion_limit: int = 200
    # Model calls one Ask question may make before it stops and says so. Trace 5bfdbc85 made 21; the target
    # is under 8. A cap, not a target: it ends a runaway turn long before recursion_limit does.
    ask_model_call_limit: int = 25
    # "native" gives Ask Anthropic's own web search and fetch; "off" leaves it the quick scans alone.
    ask_web: Literal["native", "off"] = "native"
    # Ask questions a signed-in person outside every organisation may ask in all (#314); 0 lifts the limit.
    free_questions: int = 10
    # Longest a single chat message may be, in characters; a longer one is refused before any model call. 0 lifts it.
    max_message_chars: int = 8000
    # Agent turns that may run at once across everyone; a further one gets 429. Per user it is one at a time per agent. 0 lifts it.
    agent_max_concurrent: int = 8
    # Longest a single agent turn may run, in seconds, before it is cancelled and its slot freed; set above the
    # slowest legitimate run (a large Scout Import) so it is not cut off. 0 lifts it.
    agent_run_timeout_s: int = 2700
    # Request-rate limits (M2). "report" logs what it would refuse and lets it through; "enforce" returns 429.
    rate_limit_mode: Literal["report", "enforce"] = "report"
    # Per-minute request rate by route group; 0 lifts that group. Anonymous API reads are keyed by IP, signed-in
    # calls by user, agent turns by user. Starting values, tuned after a week of report-mode logs.
    rate_limit_public_per_min: int = 120
    rate_limit_signed_in_per_min: int = 60
    rate_limit_agent_per_min: int = 10
    # Where the windows live. The default is per process, so on several instances (Vercel) each counts alone;
    # a shared store such as "async+redis://host:6379" makes the caps hold across them. One that cannot be opened falls back to per process.
    rate_limit_storage_uri: str = "async+memory://"
    # Same value as the frontend's RATE_LIMIT_FRONTEND_TOKEN: its server-side anonymous reads then skip the per-IP
    # cap, since they all come from one address. Empty counts them by IP.
    rate_limit_frontend_token: str = ""
    # Quick scans of unheld funders Ask may run in a day, across everyone: each is one search and one utility read.
    quick_scan_daily_cap: int = 200

    # How many organisations Sangam Import researches at once. It is not a ceiling on how many you can
    # ASK for: above this the agent works in waves until the list is done. Raise it and raise
    # db_pool_max_size with it — each researcher holds a pooled connection while its tools run.
    # A test pins this number against the one written into app/ingest/instructions.md.
    max_parallel_research: int = 8
    # Optional hard stops per researcher run; None means no limit. Set, the reading tools refuse past this many
    # pages and it saves what it has, and the model-call cap ends a run that loops.
    research_page_limit: int | None = None
    research_model_call_limit: int | None = None
    # Scout saves a new organisation itself once its researcher returns; one Sangam holds waits for Review.
    scout_auto_save: bool = True
    # Below this share of topics with anything in Sangam, an automatic save rolls back and waits for Review.
    auto_save_floor: float = 0.30
    # Connections this process may open. The ceiling is the database's, not ours: the Supabase project
    # allows 60 with 3 reserved, and a deployed backend runs several instances, so 10 leaves room for
    # roughly four of them plus the dashboard. The checkpointer writes on every graph step and shares
    # this pool, which is why the concurrency gates below sit under it rather than at it.
    db_pool_max_size: int = 10
    # Seconds a request waits for a free connection, and for a new one to open, before it fails.
    db_pool_timeout_s: float = 10
    db_connect_timeout_s: int = 5
    # Per statement, for every REST query run as the caller. Ask's executor and the matching reader set lower ones.
    db_statement_timeout_ms: int = 15000
    allowed_origins: str = "http://localhost:3000"
    # Vercel gives every preview deployment a fresh hostname, so an exact-match list cannot cover them. Set
    # a regex to admit them, e.g. ^https://sangam-[a-z0-9-]+\.vercel\.app$ Anchor it: an unanchored pattern.
    allowed_origin_regex: str = ""

    @field_validator(
        "model",
        "research_model",
        "utility_model",
        "sql_audit_model",
        "source_check_judge_model",
        "source_check_gap_model",
        "research_judge_model",
        "brief_summary_model",
        "identity_model", "ocr_model", "ocr_max_pages",
        "max_parallel_research", "research_page_limit", "research_model_call_limit", "ask_model_call_limit",
        "ask_web", "free_questions", "quick_scan_daily_cap", "scout_auto_save", "auto_save_floor",
        "db_pool_max_size", "db_pool_timeout_s", "db_connect_timeout_s", "db_statement_timeout_ms",
        "pool_min_free_disk_mb", "downloads_max_age_min",
        mode="before",
    )
    @classmethod
    def _blank_means_default(cls, v: object, info: ValidationInfo) -> object:
        """An unset variable reaches us as "", not as missing.

        docker-compose forwards `${DB_POOL_MAX_SIZE:-}` as an empty string, and
        a hand-edited .env line with nothing after the `=` does the same. Either
        one made an int field refuse to parse and the container refuse to boot.
        """
        if isinstance(v, str) and not v.strip():
            return cls.model_fields[info.field_name].default
        return v

    @field_validator("ask_web", mode="before")
    @classmethod
    def _ask_web_any_case(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("sql_audit_model", mode="after")
    @classmethod
    def _off_disables_the_audit(cls, v: str) -> str:
        return "" if v.strip().lower() == "off" else v

    @model_validator(mode="after")
    def _judge_follows_the_utility_tier(self) -> Settings:
        if not self.source_check_judge_model:
            self.source_check_judge_model = self.utility_model
        if not self.source_check_gap_model:
            self.source_check_gap_model = self.utility_model
        judge = self.research_judge_model.strip()
        self.research_judge_model = "" if judge.lower() == "off" else judge or self.utility_model
        summary = self.brief_summary_model.strip()
        self.brief_summary_model = "" if summary.lower() == "off" else summary or self.utility_model
        identity = self.identity_model.strip()
        self.identity_model = "" if identity.lower() == "off" else identity or self.research_model
        ocr = self.ocr_model.strip()
        ocr = "" if ocr.lower() == "off" else ocr or self.research_model
        self.ocr_model = "" if ocr.startswith("compat:") else ocr
        return self

    @model_validator(mode="after")
    def _compat_runs_alone(self) -> Settings:
        """One tier on a compat model puts every tier on one, so no model call reaches Claude; the graph keeps OpenAI."""
        tiers = {"MODEL": self.model, "RESEARCH_MODEL": self.research_model, "UTILITY_MODEL": self.utility_model}
        if self.sql_audit_model:
            tiers["SQL_AUDIT_MODEL"] = self.sql_audit_model
        tiers["SOURCE_CHECK_JUDGE_MODEL"] = self.source_check_judge_model
        tiers["SOURCE_CHECK_GAP_MODEL"] = self.source_check_gap_model
        if self.research_judge_model:
            tiers["RESEARCH_JUDGE_MODEL"] = self.research_judge_model
        if self.brief_summary_model:
            tiers["BRIEF_SUMMARY_MODEL"] = self.brief_summary_model
        if self.identity_model:
            tiers["IDENTITY_MODEL"] = self.identity_model
        if self.ocr_model:
            tiers["OCR_MODEL"] = self.ocr_model
        others = [name for name, spec in tiers.items() if not spec.startswith("compat:")]
        if others and len(others) < len(tiers):
            raise ValueError(f"a compat: tier needs every tier on compat:, but {', '.join(others)} is not "
                             "(SQL_AUDIT_MODEL may be off)")
        if not others and not (self.compat_base_url and self.compat_api_key):
            raise ValueError("compat: tiers need COMPAT_BASE_URL and COMPAT_API_KEY set")
        return self

    @property
    def db_gate_slots(self) -> int:
        """Concurrent DB-holding tasks allowed, under the pool rather than at it.

        The checkpointer writes on every graph step through the same pool, so a
        gate set to the pool size starves it and the whole graph stalls.
        """
        return max(2, self.db_pool_max_size - 3)

    @field_validator("dev_auth", "allow_dev_user", mode="before")
    @classmethod
    def _empty_flag_is_off(cls, value: object) -> object:
        return False if value == "" else value

    @property
    def auth_enabled(self) -> bool:
        return bool(self.supabase_url)

    @property
    def ask_web_enabled(self) -> bool:
        """Anthropic's web tools exist only on its own API: a compat: model, or a spare tier off it, runs Ask without them."""
        return self.ask_web == "native" and all(m.startswith("anthropic:") for m in (self.model, self.research_model))

    @property
    def graph_enabled(self) -> bool:
        return bool(self.neo4j_uri and self.openai_api_key)

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def storage_enabled(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)

    @property
    def storage_project(self) -> str:
        """The Supabase project ref Storage lives in; empty when SUPABASE_URL is not a hosted project."""
        host = urlparse(self.supabase_url).hostname or ""
        return host.removesuffix(".supabase.co") if host.endswith(".supabase.co") else ""

    @property
    def database_in_storage_project(self) -> bool:
        """Whether DATABASE_URL is the Storage project's own database, direct or through its pooler."""
        ref = self.storage_project
        if not ref:
            return False
        try:
            info = conninfo_to_dict(self.database_url)
        except Exception:  # noqa: BLE001 - a malformed DSN is simply not that project
            return False
        return info.get("host") == f"db.{ref}.supabase.co" or (info.get("user") or "").endswith(f".{ref}")

    @property
    def bucket_suffix(self) -> str:
        """storage_bucket_suffix, except on the Storage project's own database, whose rows name the plain buckets."""
        return "" if self.database_in_storage_project else self.storage_bucket_suffix

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
