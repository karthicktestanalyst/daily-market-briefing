from datetime import datetime
from pathlib import Path

from keyfree_feeds import IST
from market_snapshot import snapshot


if __name__ == '__main__':
    report = snapshot(datetime.now(IST).date())
    Path('trilingual.md').write_text(report + '\n', encoding='utf-8')
    bilingual, _ = report.split('## മലയാളം', 1)
    Path('report.md').write_text(bilingual.rstrip() + '\n', encoding='utf-8')
