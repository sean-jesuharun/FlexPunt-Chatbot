"""Search only passages authorized for this viewer and policy date."""

import json
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from threading import Lock

import chromadb
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter

from backend.planning import Viewer

DOCUMENTS = Path(__file__).resolve().parents[2] / "documents"


@dataclass(frozen=True)
class Passage:
    """Keep the source label and topic attached to each independently ranked passage."""

    id: str
    source: str
    topic: str
    text: str
    visibility: str = "public"
    valid_from: int = date.min.toordinal()
    valid_until: int = date.max.toordinal() + 1


# Keep each vacancy's pay, requirements and contract details together
# so search can return a complete job description. Other public files
# stay whole to preserve related rules and tables.
def read_public(folder: Path = DOCUMENTS / "public") -> list[Passage]:
    """Keep policy tables intact and split only the individual job descriptions."""
    splitter = MarkdownHeaderTextSplitter(headers_to_split_on=[("##", "job")])
    passages = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        if path.name != "vacancies.md":
            passages.append(Passage(path.stem, path.name, path.stem, text))
            continue

        title, body = text.split("\n", 1)
        for part in splitter.split_text(body):
            job = part.metadata["job"]
            slug = job.split(",")[0].lower().replace(" ", "-")
            passages.append(
                Passage(
                    f"job-{slug}",
                    path.name,
                    path.stem,
                    f"{title}\n## {job}\n{part.page_content}",
                )
            )
    if not passages:
        raise ValueError("No public documents mounted")
    return passages


# Combine public passages with dated internal policies. Give each
# version its own period of validity so historical questions can use
# older rules without bringing them into current answers.
def read_documents(root: Path = DOCUMENTS) -> list[Passage]:
    """Derive exclusive policy end dates from the next version of each title."""
    files = sorted(root.rglob("*.md"))
    if any(p.parent not in (root / "public", root / "internal") for p in files):
        raise ValueError("Unrecognized document location")
    passages = read_public(root / "public")
    policies = []
    for path in sorted((root / "internal").glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        title, _, stamp, *_ = text.splitlines()
        effective = datetime.strptime(stamp, "Effective date: %d %B %Y").date()
        topic = title.removeprefix("# ").lower().replace(" ", "-")
        policies.append(
            Passage(
                path.stem, path.name, topic, text, "internal", effective.toordinal()
            )
        )
    if not policies:
        raise ValueError("No internal policies mounted")

    # Walk newest first so superseded rules cannot overlap their replacements.
    next_start = {}
    for policy in sorted(policies, key=lambda p: p.valid_from, reverse=True):
        end = next_start.get(policy.topic, policy.valid_until)
        if end == policy.valid_from:
            raise ValueError("Conflicting policy effective dates")
        passages.append(replace(policy, valid_until=end))
        next_start[policy.topic] = policy.valid_from
    if len({p.id for p in passages}) != len(passages) or {
        p.source for p in passages
    } != {p.name for p in files}:
        raise ValueError("Incomplete or duplicate document inventory")
    return passages


# Build the Chroma filter for the viewer and requested date. Apply it
# before ranking so restricted or outdated passages cannot take the
# place of relevant results.
def eligible(viewer: Viewer, as_of: date) -> dict:
    """Apply the same visibility and date rules to ranking and vacancy expansion."""
    roles = (
        ["public", "internal"] if viewer.worker_id and viewer.contract else ["public"]
    )
    return {
        "$and": [
            {"visibility": {"$in": roles}},
            {"valid_from": {"$lte": as_of.toordinal()}},
            {"valid_until": {"$gt": as_of.toordinal()}},
        ]
    }


class DocumentSearch:
    """Share a read-only index between turns, never a user's chat history."""

    # Open the local Chroma store and keep the encoder ready for the first
    # search. Deferring the embedding work avoids model calls at startup.
    def __init__(self, encoder: Embeddings, model: str, directory: str = ".chroma"):
        """Defer indexing until a question needs it so health checks stay free."""
        self.encoder = encoder
        self.model = model
        self.client = chromadb.PersistentClient(path=directory)
        self.lock = Lock()

    # Reuse stored vectors when the embedding model and passages match.
    # Build missing vectors under a lock so simultaneous searches in this
    # process do not pay to index the same documents twice.
    def _index(self, passages: list[Passage]) -> chromadb.Collection:
        """Isolate incompatible vectors by hashing the model and chunk contents."""
        revision = json.dumps([self.model, [asdict(p) for p in passages]])
        name = "documents-" + sha256(revision.encode()).hexdigest()[:32]
        # Concurrent first requests must not pay for two builds of the same index.
        with self.lock:
            collection = self.client.get_or_create_collection(
                name,
                embedding_function=None,
                configuration={"hnsw": {"space": "cosine"}},
            )
            if collection.count() != len(passages):
                vectors = self.encoder.embed_documents([p.text for p in passages])
                collection.upsert(
                    ids=[p.id for p in passages],
                    embeddings=vectors,
                    documents=[p.text for p in passages],
                    metadatas=[
                        {
                            "visibility": p.visibility,
                            "source": p.source,
                            "topic": p.topic,
                            "valid_from": p.valid_from,
                            "valid_until": p.valid_until,
                        }
                        for p in passages
                    ],
                )
            if set(collection.get(include=[])["ids"]) != {p.id for p in passages}:
                raise ValueError("Index does not match source inventory")
        return collection

    # Rank permitted passages by similarity to the question and check
    # each match against the source files. When a vacancy matches, include
    # the remaining jobs so the agent can answer requests for all openings.
    def search(
        self, query: str, viewer: Viewer, as_of: date | None = None
    ) -> list[Passage]:
        """Filter before ranking, then verify the returned IDs against source metadata."""
        passages = read_documents()
        collection = self._index(passages)
        day = as_of or viewer.today
        where = eligible(viewer, day)
        matches = collection.query(
            query_embeddings=[self.encoder.embed_query(query)],
            where=where,
            n_results=min(3, len(passages)),
            include=[],
        )
        by_id = {
            p.id: p
            for p in passages
            if p.valid_from <= day.toordinal() < p.valid_until
            and (p.visibility == "public" or (viewer.worker_id and viewer.contract))
        }
        ranked = [by_id[key] for key in matches["ids"][0]]
        # A request for all jobs can rank one vacancy below the top three.
        if any(p.topic == "vacancies" for p in ranked):
            jobs = collection.get(
                where={"$and": [where, {"topic": "vacancies"}]},
                include=[],
            )
            ranked.extend(
                p for p in by_id.values() if p.id in jobs["ids"] and p not in ranked
            )
        return ranked
