#!/bin/bash
# Unattended chain: wait for round A, OCR the pages still unreadable, rebuild as round B, then write a before/after report.
# usage: autopilot.sh HARVEST_ROOT A B
set -u
H=$1 A=$2 B=$3
R=$(cd "$(dirname "$0")/.." && pwd)
D=$H/_defects/autopilot
mkdir -p "$D"
cd "$H"
log() { echo "$(date '+%F %T') $*" | tee -a "$D/status.log"; }
report() { python3 "$R/scripts/autopilot-report.py" "$H" after "$A" "$B" > "$H/_defects/autopilot-report.md" 2>> "$D/report.log"; }
die() { log "FAILED $*"; report; exit 1; }

log "START waiting for round $A"
while systemctl --user is-active --quiet "bdlaw-round$A"; do sleep 120; done
grep -q "OK 8090" "_defects/round$A/status.log" || die "round $A did not reach 8090"
log "START select unreadable pages"
python3 "$R/scripts/ocr-garbled.py" select "$H" "$H/_library$A" "$D/ocr-list.csv" > "$D/select.log" 2>&1 || die select
log "$(tail -n1 "$D/select.log")"
log "START ocr (resumable, progress in _ocr/status-list.json)"
ok=
for try in 1 2 3; do
  OCR_TMP=$H/_ocrtmp nice -n 10 python3 "$R/scripts/pdf-ocr2.py" "$H" --workers 3 --list "$D/ocr-list.csv" >> "$D/ocr.log" 2>&1 && { ok=1; break; }
  log "ocr attempt $try failed, retrying"; sleep 60
done
[ -n "$ok" ] || die ocr
[ ! -e "_md$B" ] || die "_md$B exists"
cp -al "_md$A" "_md$B" && find "_md$B" -maxdepth 1 -type f -delete || die "copy Markdown"
log "START apply OCR readings"
python3 "$R/scripts/ocr-garbled.py" apply "$H" "$D/ocr-list.csv" "$H/_text$B" "$H/_md$B" > "$D/apply.log" 2>&1 || die apply
log "$(tail -n1 "$D/apply.log")"
python3 "$R/scripts/pdf-txt-to-md.py" "$H/_text$B" "$H/_md$B" "$HOME/Documents/Shared/BDLAW/acts" > "$D/markdown.log" 2>&1 || die markdown
log "START rebuild round $B"
CONVERTED=1 bash "$R/scripts/rebuild-round.sh" "$H" "$B" > "$D/rebuild.log" 2>&1 || die "rebuild round $B"
report
log "DONE report in _defects/autopilot-report.md"
