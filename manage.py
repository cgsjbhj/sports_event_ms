#!/usr/bin/env python
"""Django 管理入口：runserver、migrate、makemigrations、test 等命令都经由本文件执行。"""

import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sports_event_ms.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
