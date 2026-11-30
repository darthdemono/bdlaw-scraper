#!/bin/bash
# second Bijoy pass (English capitals), then polish the 100k gazette notices into the library, then rebuild the review site
set -u
R=/mnt/wd-blue/BDLAW-harvest
cd /home/darthdemono/Code/penalcode-harvest
export PYTHONPATH=src
echo "start $(date -Is)" > $R/_polish/gazette-pipeline.log
REFIX_ONLY_ENG=1 nice -n 8 python3 scripts/legacy-refix.py $R $R/_polish/audit.csv >> $R/_polish/gazette-pipeline.log 2>&1
echo "refix rc=$? $(date -Is)" >> $R/_polish/gazette-pipeline.log
nice -n 8 python3 scripts/md-polish.py $R --sources dppold --workers 3 --out _library >> $R/_polish/gazette-pipeline.log 2>&1
echo "polish rc=$? $(date -Is)" >> $R/_polish/gazette-pipeline.log
