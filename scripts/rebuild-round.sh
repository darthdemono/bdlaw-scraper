#!/bin/bash
# Reconvert the legacy-font PDFs, rebuild Markdown, library and site beside the old ones, scan, and serve the result on 8090.
# usage: rebuild-round.sh HARVEST_ROOT N      (writes _text$N _md$N _library$N _site-src$N _site-dist$N _defects/round$N)
# CONVERTED=1: _md$N is already prepared, start at the polish step
set -u
H=$1 N=$2
R=$(cd "$(dirname "$0")/.." && pwd)
V=$HOME/Code/vellum
D=$H/_defects/round$N
mkdir -p "$D" "$H/_text$N"
cd "$H"
[ -n "${CONVERTED:-}" ] || [ ! -e "_md$N" ] || { echo "_md$N exists, pick another N" >&2; exit 1; }
for d in "_library$N" "_site-src$N" "_site-dist$N"; do [ ! -e "$d" ] || { echo "$d exists, pick another N" >&2; exit 1; }; done
log() { echo "$(date '+%F %T') $*" | tee -a "$D/status.log"; }
step() { log "START $1"; shift; "$@" || { log "FAILED"; exit 1; }; log "DONE"; }

if [ -z "${CONVERTED:-}" ]; then
cp -n _text/triage.csv "_text$N/"
step legacy python3 "$R/scripts/pdf-legacy-to-txt.py" "$H" "$H/_text$N" > "$D/legacy.log" 2>&1
cp -al _md "_md$N" && find "_md$N" -maxdepth 1 -type f -delete  # links, so unchanged files cost no space
step unlink python3 - "$H" "$N" <<'PY'
import csv, sys
from pathlib import Path
h, n = Path(sys.argv[1]), sys.argv[2]
ocr = {(r[0], r[1]) for r in csv.reader(open(h / "_ocr/text-defects.csv")) if r}
gone = kept = 0
for r in csv.reader(open(h / f"_text{n}/legacy.csv")):
    if len(r) < 3 or r[2] != "ok":
        continue
    if (r[0], r[1]) in ocr or (h / "_ocr" / r[0] / r[1]).is_dir():  # already replaced by OCR text
        (h / f"_text{n}" / r[0] / (r[1] + ".txt")).unlink(missing_ok=True)
        kept += 1
        continue
    p = h / f"_md{n}" / r[0] / (r[1].removesuffix(".pdf") + ".md")
    if p.exists():
        p.unlink()
        gone += 1
print("to rebuild", gone, "kept from OCR", kept)
PY
step markdown python3 "$R/scripts/pdf-txt-to-md.py" "$H/_text$N" "$H/_md$N" "$HOME/Documents/Shared/BDLAW/acts" > "$D/markdown.log" 2>&1
fi
L=$H/_text-legacy-fixed  # legacy PDFs reconverted separately; laid over an already prepared _md$N
if [ -n "${CONVERTED:-}" ] && [ -d "$L" ]; then
  while systemctl --user -q is-active bdlaw-legacy; do sleep 60; done
  grep -q '"state": "done"' "$L/legacy-status.json" || { log "FAILED legacy reconversion incomplete"; exit 1; }
  step overlay python3 "$R/scripts/legacy-overlay.py" "$H" "$L" "$H/_text$N" "$H/_md$N" > "$D/overlay.log" 2>&1
  step legacy-markdown python3 "$R/scripts/pdf-txt-to-md.py" "$L" "$H/_md$N" "$HOME/Documents/Shared/BDLAW/acts" > "$D/legacy-markdown.log" 2>&1
fi
cp -n _polish/polish.csv "$D/polish-previous.csv"
step polish python3 "$R/scripts/md-polish.py" "$H" --md "_md$N" --out "_library$N" --workers 3 > "$D/polish.log" 2>&1
step dedupe python3 "$R/scripts/library-dedupe.py" "_library$N" "_library$N-dups" > "$D/dedupe.log" 2>&1
pages=$(find "_library$N" -name '*.md' | wc -l)
log "library pages $pages"
[ "$pages" -ge 55000 ] || { log "FAILED page count too low"; exit 1; }
mkdir -p "_site-src$N"
cp -al _site-src2/acts _site-src2/index.md "_site-src$N/" && cp -al "_library$N" "_site-src$N/library" || { log "FAILED site source"; exit 1; }
sed "s/_site-src2/_site-src$N/; s/_site-dist2/_site-dist$N/; s/_site-cache2/_site-cache$N/" _polish/bdlaw-fix.config.mjs > "_polish/bdlaw-round$N.config.mjs"
for s in defect-scan defect-scan2 defect-scan3 defect-split; do
  step "$s" python3 "$R/scripts/$s.py" "$H/_site-src$N/library" "$D/$s.tsv" > "$D/$s.log" 2>&1
done
step refine python3 "$R/scripts/defect-refine.py" "$H/_site-src$N" "$D/defect-scan.tsv" "$D/refined.tsv" > "$D/refine.log" 2>&1
step build env NODE_OPTIONS=--max-old-space-size=9000 node "$V/bin/vellum.mjs" build "$H/_polish/bdlaw-round$N.config.mjs" > "$D/build.log" 2>&1
step search python3 "$R/scripts/defect-search.py" "$H/_site-dist$N/search.json" "$D/search.tsv" > "$D/search.log" 2>&1
node "$R/site/serve.mjs" "$H/_site-dist$N" 8091 > /dev/null 2>&1 & p=$!
sleep 10
ok=1
for u in / /search.json /sitemap.xml /index.css; do curl -fsS -o /dev/null --max-time 60 "http://localhost:8091$u" || ok=0; done
kill $p
[ $ok = 1 ] || { log "FAILED smoke test, 8090 unchanged"; exit 1; }
systemctl --user stop bdlaw-review-site
systemd-run --user --quiet --unit=bdlaw-review-site node "$R/site/serve.mjs" "$H/_site-dist$N" 8090 || { log "FAILED switch"; exit 1; }
sleep 10
curl -fsS -o /dev/null --max-time 60 http://localhost:8090/ && log "OK 8090 serves _site-dist$N" || log "FAILED 8090 check"
