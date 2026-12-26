# -*- coding: utf-8 -*-
"""生成页面原型的整页截图命令（agent-browser batch），截图写入 doc/gen/figures/pages/，供产品方案第 7 章插图。

用法（在项目根目录执行）：
  python doc/gen/page_shots.py <commands.json>
  npx --yes agent-browser --session mockups --executable-path "<Edge 路径>" --allow-file-access set viewport 1440 900
  npx --yes agent-browser --session mockups batch --json < commands.json
截图前先执行 python doc/gen/build.py 重新生成页面原型。"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402

PNG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figures', 'pages').replace(os.sep, '/')
BASE = 'file:///' + build.OUT.replace(os.sep, '/')

if __name__ == '__main__':
    os.makedirs(PNG_DIR, exist_ok=True)
    cmds = []
    for pid in build.PAGE_ORDER:
        cmds.append(['open', f'{BASE}/{pid}.html'])
        cmds.append(['screenshot', '--full', f'{PNG_DIR}/{pid}.png'])
    with open(sys.argv[1], 'w', encoding='utf-8') as f:
        json.dump(cmds, f)
    sys.stdout.reconfigure(encoding='utf-8')
    print(f'{len(build.PAGE_ORDER)} 个页面的截图命令 -> {sys.argv[1]}；PNG 输出到 {PNG_DIR}')
