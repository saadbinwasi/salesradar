#!/bin/zsh
# Khaadi sirf Pakistani IP se chalta hai, isliye ye Mac se chalta hai.
cd "$(dirname "$0")/backend" || exit 1
source venv/bin/activate
DB_SYNC=1 SYNC_ONLY_BRANDS=Khaadi python runner.py --once --only products --scraper khaadi
python slack_notify.py finish
echo
echo "Khatam. Ye window band kar sakte hain."
