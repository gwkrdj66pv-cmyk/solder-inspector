#!/bin/bash
# Start the live inspector from this folder, with the original camera defaults.
cd "$(dirname "$0")" || exit 1
if [ -x .venv/bin/python ]; then
  python_path=.venv/bin/python
elif [ -x ../solder-inspector-old/.venv/bin/python ]; then
  python_path=../solder-inspector-old/.venv/bin/python
else
  echo 'Окружение .venv не найдено. Открой README.txt: там команды первой установки.'
  read -r -p 'Нажми Enter для выхода… '
  exit 1
fi
"$python_path" inspector_live.py "$@"
result=$?
if [ "$result" -ne 0 ]; then
  read -r -p 'Нажми Enter, чтобы закрыть окно… '
fi
exit "$result"
