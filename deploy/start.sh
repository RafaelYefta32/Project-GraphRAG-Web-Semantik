#!/usr/bin/env bash
# Start-up container: muat TDB1 -> jalankan Fuseki -> cek jumlah triple -> jalankan FastAPI.
set -euo pipefail
cd "$(dirname "$0")/.."

JAR="${FUSEKI_HOME:-/opt/fuseki}/fuseki-server.jar"
DB="fuseki/databases/konservasi_tdb1"
FUSEKI_PORT="${FUSEKI_PORT:-3030}"
FUSEKI_HEAP="${FUSEKI_HEAP:-2g}"
export FUSEKI_BASE="$PWD/fuseki/run"
export FUSEKI_URL="http://localhost:${FUSEKI_PORT}"
mkdir -p "$DB" "$FUSEKI_BASE"

# 1. Isi TDB1 sebelum Fuseki hidup, sehingga InfModel (/konservasi_reasoned)
#    langsung menghitung inferensi R1-R9 di atas data lengkap tanpa restart.
if [ ! -f "$DB/nodes.dat" ]; then
  echo "[start] memuat ontologi ke TDB1..."
  java -cp "$JAR" tdb.tdbloader --loc="$DB" ontology/ontology_tbox.ttl ontology/data_abox.ttl
fi

# 2. Fuseki di latar belakang (hanya bisa diakses dari dalam container).
#    Config disalin dengan path absolut: Jena menafsirkan <file:fuseki/...> relatif
#    terhadap folder file config, bukan folder kerja, sehingga path relatif bisa meleset.
ROOT_URI="file://${PWD}"
CONFIG="$FUSEKI_BASE/config.ttl"
sed -e "s#<file:fuseki/konservasi.rules>#<${ROOT_URI}/fuseki/konservasi.rules>#" \
    -e "s#tdb:location \"fuseki/databases/konservasi_tdb1\"#tdb:location \"${PWD}/${DB}\"#" \
    fuseki/config_fuseki2_reasoning.ttl > "$CONFIG"
echo "[start] menjalankan Fuseki ${FUSEKI_PORT}..."
java "-Xmx${FUSEKI_HEAP}" "-Dhttp.agent=KonservasiGraphRAG-App/1.0" ${JAVA_EXTRA_OPTS:-} \
  -jar "$JAR" --port="$FUSEKI_PORT" --config="$CONFIG" &
FUSEKI_PID=$!
trap 'kill $FUSEKI_PID 2>/dev/null || true' EXIT

count() {
  curl -fsS --data-urlencode 'query=SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }' \
    -H 'Accept: text/csv' "${FUSEKI_URL}/$1/sparql" | tail -n 1 | tr -d '\r'
}
for _ in $(seq 1 90); do
  if curl -fsS -o /dev/null "${FUSEKI_URL}/\$/ping"; then break; fi
  kill -0 "$FUSEKI_PID" 2>/dev/null || { echo "[start] Fuseki berhenti, lihat log di atas"; exit 1; }
  sleep 1
done
echo "[start] raw      : $(count konservasi) triple (target 3774)"
echo "[start] reasoned : $(count konservasi_reasoned) triple (target 5864)"

# 3. FastAPI melayani API dan frontend di port publik Spaces.
echo "[start] menjalankan FastAPI di port ${PORT:-7860}..."
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-7860}" --proxy-headers --forwarded-allow-ips='*'
