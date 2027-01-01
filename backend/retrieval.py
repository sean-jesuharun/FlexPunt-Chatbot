"""Index public Markdown once per revision and search it with Qwen embeddings."""

import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from threading import Lock

import chromadb
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter

PUBLIC = Path(__file__).resolve().parents[1] / "documents" / "public"


@dataclass(frozen=True)
class Passage:
    """Keep the source label and topic attached to each independently ranked passage."""

    id: str
    source: str
    topic: str
    text: str


def read_public(folder: Path = PUBLIC) -> list[Passage]:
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


class PublicSearch:
    """Share a read-only index between turns, never a user's chat history."""

    def __init__(self, encoder: Embeddings, model: str, directory: str = ".chroma"):
        """Defer indexing until a question needs it so health checks stay free."""
        self.encoder = encoder
        self.model = model
        self.client = chromadb.PersistentClient(path=directory)
        self.lock = Lock()

    def _index(self, passages: list[Passage]) -> chromadb.Collection:
        """Isolate incompatible vectors by hashing the model and chunk contents."""
        revision = json.dumps([self.model, [asdict(p) for p in passages]])
        name = "public-" + sha256(revision.encode()).hexdigest()[:32]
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
                        {"visibility": "public", "source": p.source, "topic": p.topic}
                        for p in passages
                    ],
                )
        return collection

    def search(self, query: str) -> list[Passage]:
        """Rank only public IDs and return text from the current source revision."""
        passages = read_public()
        collection = self._index(passages)
        matches = collection.query(
            query_embeddings=[self.encoder.embed_query(query)],
            where={"visibility": "public"},
            n_results=min(3, len(passages)),
            include=[],
        )
        by_id = {p.id: p for p in passages}
        ranked = [by_id[key] for key in matches["ids"][0]]
        # A request for all jobs can rank one vacancy below the top three.
        if any(p.topic == "vacancies" for p in ranked):
            jobs = collection.get(
                where={"$and": [{"visibility": "public"}, {"topic": "vacancies"}]},
                include=[],
            )
            ranked.extend(
                p for p in passages if p.id in jobs["ids"] and p not in ranked
            )
        return ranked
