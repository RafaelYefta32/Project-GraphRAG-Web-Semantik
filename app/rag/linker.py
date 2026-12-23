"""Entity linking pertanyaan bahasa alami -> URI ontologi.

Dua lapis (sejalan dengan Entity Resolution Tahap 2):
1. Leksikal: istilah katalog (ex:search_terms, nama ilmiah, label) yang muncul utuh
   di pertanyaan -> skor 1.0. Kecocokan terpanjang menang (mis. "taman nasional
   komodo" mengalahkan "komodo").
2. Semantik (SBERT): n-gram pertanyaan yang belum tertaut dibandingkan dengan
   embedding seluruh istilah memakai cosine similarity; diterima bila >= ambang.
   Menangani salah eja / variasi ("macan loreng sumatra", "badak bercula 1").
Istilah yang tidak lolos ambang TIDAK ditautkan -> dasar penolakan jawaban di luar KG.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

import numpy as np

from ..config import LINK_THRESHOLD
from .catalog import Catalog, get_catalog, norm
from .embed import encode

STOPWORDS = set(
    """apa apakah siapa mana dimana di ke dari yang dan atau dengan untuk pada dalam
    ini itu adalah ialah saja berapa bagaimana mengapa kenapa kapan tolong sebutkan
    jelaskan tampilkan daftar ada punya memiliki sedang masih sudah akan bisa dapat
    kah lah pun para semua seluruh setiap tentang terhadap oleh sebagai juga hanya
    satwa hewan binatang spesies jenis status data informasi info terancam punah
    kawasan taman nasional ancaman regulasi aturan hidup tinggal habitat populasi
    the a an of in is are what which where how many who does do to for and or by
    animal animals species""".split()
)
# token pertanyaan yang tidak boleh menjadi bagian n-gram kandidat entitas
QUESTION_WORDS = set("apa apakah siapa mana dimana berapa bagaimana mengapa kenapa kapan what which where how who".split())


@dataclass
class Mention:
    uri: str
    text: str
    start: int
    end: int
    score: float
    method: str  # "lexical" | "sbert"
    matched_term: str

    def to_dict(self, catalog: Catalog) -> dict:
        ent = catalog.get(self.uri)
        return {
            **(ent.to_dict() if ent else {"uri": self.uri}),
            "text": self.text,
            "score": round(float(self.score), 3),
            "method": self.method,
            "matched_term": self.matched_term,
        }


class Linker:
    def __init__(self, catalog: Catalog | None = None) -> None:
        self.catalog = catalog or get_catalog()
        pairs = sorted({(t, e.uri) for e in self.catalog.entities.values() for t in e.terms})
        self.terms = [t for t, _ in pairs]
        self.term_uri = [u for _, u in pairs]
        self.term_emb = encode(self.terms)
        self._lex = [
            (re.compile(r"(?<![\w])" + re.escape(t) + r"(?![\w])"), t, u)
            for t, u in pairs
            if len(t) >= 4
        ]
        # kata pertama nama umum yang dipakai >= 2 satwa berbeda (nama lokal Indonesia)
        heads: dict[str, set[str]] = {}
        for e in self.catalog.by_category("taxon"):
            name = norm(e.label).split()
            if len(name) >= 2 and e.label != e.scientific:
                heads.setdefault(name[0], set()).add(e.uri)
        self.heads = {w: us for w, us in heads.items() if len(us) >= 2}

    # ------------------------------------------------------------------
    def link(self, question: str) -> list[Mention]:
        q = norm(question)
        found: list[Mention] = []
        for rx, term, uri in self._lex:
            for m in rx.finditer(q):
                found.append(Mention(uri, m.group(0), m.start(), m.end(), 1.0, "lexical", term))
        found.sort(key=lambda m: (-(m.end - m.start), m.start))
        chosen: list[Mention] = []
        for m in found:
            same_span = [c for c in chosen if (c.start, c.end) == (m.start, m.end)]
            overlap = [c for c in chosen if c.start < m.end and m.start < c.end]
            if same_span and len(same_span) == len(overlap):
                if m.uri not in {c.uri for c in same_span}:
                    chosen.append(m)  # istilah ambigu: simpan semua kandidat URI
            elif not overlap:
                chosen.append(m)

        chosen += self._semantic(q, chosen)
        # "rentan perdagangan/terhadap ..." = kata sifat biasa, bukan kategori IUCN VU
        chosen = [m for m in chosen if not (m.uri.endswith("#IUCN_VU") and m.text == "rentan"
                  and re.match(r"\s+(terhadap|perdagangan|diperdagangkan|diburu|perburuan)", q[m.end:]))]
        chosen.sort(key=lambda m: m.start)
        return chosen

    def _ngrams(self, q: str, taken: list[Mention]) -> list[tuple[str, int, int]]:
        toks = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[\w'.-]+", q)]
        out = []
        for n in range(1, 5):
            for i in range(len(toks) - n + 1):
                span = toks[i : i + n]
                s, e = span[0][1], span[-1][2]
                words = [w for w, _, _ in span]
                if any(c.start < e and s < c.end for c in taken):
                    continue
                if words[0] in STOPWORDS or words[-1] in STOPWORDS:
                    continue
                if any(w in QUESTION_WORDS for w in words) or all(w in STOPWORDS for w in words):
                    continue
                if n == 1 and len(words[0]) < 4:
                    continue
                out.append((q[s:e], s, e))
        return out

    def _semantic(self, q: str, taken: list[Mention]) -> list[Mention]:
        """SBERT + gerbang kemiripan karakter.

        Cosine SBERT saja terlalu longgar untuk n-gram pendek (mis. "paus" ~ "varanus"
        0.91), jadi kandidat juga wajib mirip secara ortografis dengan istilah acuan
        (SequenceMatcher >= 0.75). Hasilnya: salah eja / variasi ejaan tertaut,
        tetapi nama yang berbeda ("harimau jawa" vs "harimau sumatera") ditolak.
        """
        grams = self._ngrams(q, taken)
        cands: list[Mention] = []
        if grams:
            sims = encode([g for g, _, _ in grams]) @ self.term_emb.T
            for gi, (g, s, e) in enumerate(grams):
                for j in np.argsort(-sims[gi])[:5]:
                    cos = float(sims[gi, j])
                    if cos < LINK_THRESHOLD:
                        break
                    ratio = SequenceMatcher(None, g, self.terms[j]).ratio()
                    if ratio >= 0.75:
                        score = (cos + ratio) / 2
                        cands.append(Mention(self.term_uri[j], g, s, e, score, "sbert", self.terms[j]))
                        break
        cands.sort(key=lambda m: (-(m.end - m.start), -m.score))
        out: list[Mention] = []
        for m in cands:
            if not any(c.start < m.end and m.start < c.end for c in out + taken):
                out.append(m)
        out += self._heads(q, taken + out)
        return out

    def _heads(self, q: str, taken: list[Mention]) -> list[Mention]:
        """Kata kepala nama umum ("orangutan", "badak", "penyu") -> semua spesies anggotanya.

        Hanya bila kata itu tidak diikuti kata penjelas lain (mis. "penyu belimbing"
        tidak ditautkan ke penyu yang ada, karena itu spesies lain di luar KG).
        """
        toks = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[\w'.-]+", q)]
        out = []
        for i, (w, s, e) in enumerate(toks):
            if w not in self.heads or any(c.start < e and s < c.end for c in taken):
                continue
            nxt = toks[i + 1][0] if i + 1 < len(toks) else None
            if nxt is not None and nxt not in STOPWORDS and nxt not in QUESTION_WORDS:
                continue
            for uri in sorted(self.heads[w]):
                out.append(Mention(uri, w, s, e, 0.9, "head", w))
        return out

    def suggest(self, question: str, k: int = 3) -> list[dict]:
        """Entitas terdekat (di bawah ambang) untuk saran "mungkin maksud Anda"."""
        grams = self._ngrams(norm(question), [])
        if not grams:
            return []
        sims = encode([g for g, _, _ in grams]) @ self.term_emb.T
        best: dict[str, float] = {}
        for gi, (g, _, _) in enumerate(grams):
            for j in np.argsort(-sims[gi])[:10]:
                ratio = SequenceMatcher(None, g, self.terms[j]).ratio()
                if ratio < 0.6 or sims[gi, j] < 0.6:
                    continue
                u = self.term_uri[j]
                best[u] = max(best.get(u, 0.0), (float(sims[gi, j]) + ratio) / 2)
        top = sorted(best.items(), key=lambda x: -x[1])[:k]
        return [{**self.catalog.get(u).to_dict(), "score": round(s, 3)} for u, s in top]


_linker: Linker | None = None


def get_linker() -> Linker:
    global _linker
    if _linker is None:
        _linker = Linker()
    return _linker
