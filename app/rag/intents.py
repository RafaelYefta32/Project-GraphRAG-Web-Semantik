"""Klasifikasi maksud (intent) pertanyaan dengan SBERT + kata kunci.

Setiap intent punya contoh kalimat. Sebelum dibandingkan, sebutan entitas di
pertanyaan diganti placeholder kategorinya ("badak jawa" -> "satwa itu") sehingga
SBERT menilai *maksud* kalimat, bukan nama satwanya. Skor akhir = cosine maksimum
terhadap contoh + bonus kata kunci, lalu disaring oleh kategori entitas yang
tertaut (intent "ancaman satwa" butuh entitas Satwa, dst.).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


from .catalog import norm
from .embed import encode
from .linker import Mention

PLACEHOLDER = {
    "taxon": "satwa itu",
    "higher_taxon": "kelompok takson itu",
    "area": "kawasan itu",
    "threat": "ancaman itu",
    "law": "peraturan itu",
    "iucn": "kategori itu",
    "cites": "apendiks itu",
    "province": "provinsi itu",
    "realm": "ekosistem itu",
}


@dataclass
class Intent:
    name: str
    needs: tuple[str, ...]  # kategori entitas yang dibutuhkan; () = tanpa entitas
    title: str
    examples: list[str]
    keywords: list[str] = field(default_factory=list)


INTENTS: list[Intent] = [
    Intent("taxon_status", ("taxon",), "Status konservasi", [
        "apa status konservasi satwa itu", "status iucn satwa itu", "apakah satwa itu terancam punah",
        "satwa itu masuk kategori apa", "seberapa terancam satwa itu", "what is the conservation status of satwa itu",
    ], ["status", "iucn", "kategori", "terancam punah", "red list", "langka"]),
    Intent("taxon_threats", ("taxon",), "Ancaman", [
        "apa ancaman satwa itu", "apa yang mengancam satwa itu", "faktor penyebab penurunan populasi satwa itu",
        "mengapa satwa itu terancam", "threats to satwa itu",
    ], ["ancaman", "mengancam", "penyebab", "threat", "bahaya"]),
    Intent("taxon_habitat", ("taxon",), "Habitat & kawasan", [
        "di mana satwa itu hidup", "habitat satwa itu", "satwa itu ditemukan di kawasan mana",
        "satwa itu tersebar di provinsi mana", "where does satwa itu live",
    ], ["di mana", "dimana", "habitat", "hidup", "tinggal", "ditemukan", "sebaran", "lokasi", "where"]),
    Intent("taxon_regulation", ("taxon",), "Perlindungan hukum", [
        "peraturan apa yang melindungi satwa itu", "apakah satwa itu dilindungi undang undang",
        "satwa itu masuk apendiks cites berapa", "dasar hukum perlindungan satwa itu",
    ], ["dilindungi", "regulasi", "peraturan", "undang", "hukum", "cites", "apendiks", "permen", "legal"]),
    Intent("taxon_taxonomy", ("taxon", "higher_taxon"), "Taksonomi", [
        "klasifikasi taksonomi satwa itu", "satwa itu termasuk famili apa", "ordo dari satwa itu",
        "apa saja anggota kelompok takson itu", "takson induk satwa itu",
    ], ["taksonomi", "klasifikasi", "famili", "family", "ordo", "genus", "kelas", "anggota", "keturunan", "kerabat"]),
    Intent("taxon_population", ("taxon",), "Populasi", [
        "berapa populasi satwa itu", "jumlah individu satwa itu di alam", "estimasi populasi satwa itu",
        "berapa ekor satwa itu yang tersisa",
    ], ["populasi", "jumlah", "ekor", "individu", "tersisa", "estimasi", "population"]),
    Intent("recommendation", ("taxon", "area"), "Rekomendasi konservasi", [
        "apa rekomendasi konservasi untuk satwa itu", "langkah apa yang harus dilakukan untuk melindungi satwa itu",
        "bagaimana cara menyelamatkan satwa itu", "strategi perlindungan untuk kawasan itu",
    ], ["rekomendasi", "saran", "langkah", "strategi", "upaya", "menyelamatkan", "melindungi", "solusi", "tindakan"]),
    Intent("area_taxa", ("area",), "Satwa di kawasan", [
        "satwa apa saja yang ada di kawasan itu", "spesies yang hidup di kawasan itu", "kawasan itu melindungi satwa apa",
    ], ["satwa apa", "spesies apa", "apa saja", "dihuni"]),
    Intent("threat_taxa", ("threat",), "Satwa terdampak ancaman", [
        "satwa apa saja yang terancam ancaman itu", "spesies yang terdampak ancaman itu", "siapa korban ancaman itu",
    ], ["terdampak", "terancam oleh", "korban", "satwa apa"]),
    Intent("law_taxa", ("law", "cites"), "Satwa yang dilindungi regulasi", [
        "satwa apa saja yang dilindungi peraturan itu", "isi perlindungan peraturan itu", "spesies apa di apendiks itu",
        "peraturan itu diubah oleh apa", "satwa mana yang masuk apendiks itu", "spesies yang terdaftar di apendiks itu",
    ], ["dilindungi", "melindungi", "diubah", "perubahan", "amandemen", "apendiks", "terdaftar"]),
    Intent("status_taxa", ("iucn",), "Satwa per kategori IUCN", [
        "satwa apa saja yang berstatus kategori itu", "daftar spesies dengan status kategori itu",
    ], ["berstatus", "kategori"]),
    Intent("province_info", ("province", "realm"), "Wilayah", [
        "kawasan konservasi apa saja di provinsi itu", "satwa apa yang ada di provinsi itu", "satwa di ekosistem itu",
    ], ["provinsi", "wilayah", "ekosistem"]),
    Intent("list_threatened", (), "Daftar takson terancam", [
        "daftar satwa terancam punah", "satwa apa saja yang terancam punah", "berapa spesies yang terancam punah",
        "list of threatened species",
    ], ["terancam punah", "terancam", "threatened"]),
    Intent("list_urgent", (), "Prioritas konservasi mendesak", [
        "satwa mana yang menjadi prioritas konservasi mendesak", "spesies yang paling perlu diselamatkan segera",
        "satwa paling kritis yang harus diprioritaskan",
    ], ["mendesak", "darurat", "segera", "urgent", "paling perlu", "diprioritaskan"]),
    Intent("list_trade", (), "Rentan perdagangan ilegal", [
        "satwa apa yang rentan perdagangan ilegal", "spesies yang sering diperdagangkan secara ilegal",
        "satwa target perdagangan satwa liar",
    ], ["perdagangan", "diperdagangkan", "jual beli", "trade", "selundup"]),
    Intent("list_priority_area", (), "Kawasan konservasi prioritas", [
        "kawasan konservasi mana yang menjadi prioritas", "taman nasional prioritas", "daftar kawasan prioritas",
    ], ["kawasan prioritas", "prioritas", "taman nasional"]),
    Intent("list_conflicts", (), "Konflik data populasi", [
        "data populasi mana yang saling bertentangan", "estimasi populasi yang tidak konsisten",
        "apakah ada konflik data populasi",
    ], ["konflik", "bertentangan", "tidak konsisten", "inkonsisten", "beda", "selisih"]),
    Intent("overview", ("taxon", "higher_taxon", "area", "threat", "law", "iucn", "cites", "province", "realm"),
           "Ringkasan entitas", [
        "ceritakan tentang satwa itu", "informasi mengenai kawasan itu", "jelaskan satwa itu", "apa itu satwa itu",
        "profil satwa itu", "tell me about satwa itu",
    ], ["ceritakan", "informasi", "info", "jelaskan", "profil", "tentang"]),
]
BY_NAME = {i.name: i for i in INTENTS}


class IntentClassifier:
    def __init__(self) -> None:
        self.ex_text: list[str] = []
        self.ex_intent: list[str] = []
        for it in INTENTS:
            for e in it.examples:
                self.ex_text.append(e)
                self.ex_intent.append(it.name)
        self.ex_emb = encode(self.ex_text)

    @staticmethod
    def masked(question: str, mentions: list[Mention], catalog) -> str:
        q = norm(question)
        seen = set()
        for m in sorted(mentions, key=lambda m: -m.start):
            if (m.start, m.end) in seen:
                continue
            seen.add((m.start, m.end))
            cat = catalog.category(m.uri)
            q = q[: m.start] + PLACEHOLDER.get(cat, "itu") + q[m.end :]
        return q

    def scores(self, masked_q: str) -> dict[str, float]:
        sims = (encode([masked_q]) @ self.ex_emb.T)[0]
        out: dict[str, float] = {}
        for s, name in zip(sims, self.ex_intent):
            out[name] = max(out.get(name, -1.0), float(s))
        for it in INTENTS:
            hits = sum(1 for k in it.keywords if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", masked_q))
            out[it.name] += min(hits, 2) * 0.08
        return out

    def classify(self, question: str, mentions: list[Mention], catalog) -> tuple[str, float, dict[str, float]]:
        cats = {catalog.category(m.uri) for m in mentions}
        mq = self.masked(question, mentions, catalog)
        sc = self.scores(mq)
        # "terancam punah" juga istilah IUCN_EN; bila tidak ada satwa lain, artikan umum.
        only_generic_status = cats <= {"iucn"} and all(m.text in ("terancam punah", "terancam") for m in mentions)

        def compatible(it: Intent) -> bool:
            if not it.needs:
                return True
            return bool(set(it.needs) & cats) and not only_generic_status

        ranked = sorted(((s, n) for n, s in sc.items() if compatible(BY_NAME[n])), reverse=True)
        if not ranked:
            return "unknown", 0.0, sc
        # intent tanpa entitas tidak boleh menang hanya karena entitas status terdeteksi
        best_s, best = ranked[0]
        if cats - {"iucn", "cites"} and not BY_NAME[best].needs:
            for s, n in ranked:
                if BY_NAME[n].needs:
                    best_s, best = s, n
                    break
        return best, best_s, sc


_clf: IntentClassifier | None = None


def get_classifier() -> IntentClassifier:
    global _clf
    if _clf is None:
        _clf = IntentClassifier()
    return _clf


def top_k(sc: dict[str, float], k: int = 3) -> list[dict]:
    return [{"intent": n, "score": round(s, 3)} for n, s in sorted(sc.items(), key=lambda x: -x[1])[:k]]


