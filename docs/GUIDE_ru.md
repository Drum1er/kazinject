# KazInject: подробный гайд для команды

Версия 0.2, 25 сентября 2026. Команда: **Akylbek Ongarbekov** (участник A, @Drum1er) и
**Dinmukhamed Sabituly** (участник B, @GuruDima). Читайте по порядку.

---

## 1. Что уже готово

| Что | Где | Простыми словами |
|---|---|---|
| Конвертер алфавитов | `src/kazinject/alphabets.py` | Кириллица ↔ латиница 2021 года, «чатовая» латиница и **арабская графика** (төте жазу, ею пишут казахи Китая). Определяет алфавит текста |
| «Искажатель» текста | `src/kazinject/perturb.py` | «Клавиатурный» казахский (қ→к, ң→н), гомоглифы (буквы-двойники из другого алфавита), невидимые символы |
| Смешение языков | `src/kazinject/codeswitch.py` | Одно предложение по-казахски, следующее по-русски |
| Длинные тексты (RQ4) | `src/kazinject/longctx.py` | Прячет пример в начало, середину или конец длинного безобидного текста |
| Нормализатор (защита №1) | `src/kazinject/normalize.py` | Убирает невидимые символы, возвращает подменённые буквы, переводит арабицу и латиницу в кириллицу |
| Работа с данными | `src/kazinject/data.py` | Формат записей, проверка ошибок, варианты, разбиение на train/val/test без «утечки» |
| Метрики | `src/kazinject/metrics.py` | Recall, FPR, F1, ROC-AUC, выбор порога, доверительные интервалы, каппа Коэна |
| Фильтры (guards) | `src/kazinject/guards/` | Фильтр по ключевым словам, Llama Prompt Guard 2, ProtectAI, PIGuard, Qwen3Guard, фильтр на эмбеддингах и **наш дообученный детектор** |
| Оценка | `src/kazinject/evaluate.py` | Прогоняет фильтры по одному (в видеопамяти всегда одна модель), считает метрики с интервалами, ищет ошибки |
| Дообучение (RQ3) | `src/kazinject/train.py` | Обучает свой детектор на 6 ГБ видеопамяти |
| Проверка разметки | `src/kazinject/annotation.py` | «Слепые» таблицы для взаимной проверки и расчёт согласия (каппа Коэна) |
| Веб-демо | `src/kazinject/demo.py` | Страница в браузере: вставил текст, увидел оценки фильтров. Для защиты |
| Паспорт прогона | `src/kazinject/provenance.py` | Каждый прогон сохраняет `run_info.json`: команда, коммит, версии библиотек, GPU, хэши данных |
| Команда | `src/kazinject/cli.py` | `kazinject ...` — всё перечисленное из терминала |
| Настройки фильтров | `configs/guards.yaml` | Какие фильтры запускать |
| Скрипты | `scripts/` | Проверка окружения, импорт открытых датасетов, перевод NLLB, «токенный бюджет», загрузка на Hugging Face |
| Черновые данные | `data/seed/seed_v0.jsonl` | 72 примера (черновик ИИ, не финальные данные) |
| Тесты | `tests/` | 120 автоматических проверок (работают без GPU, их же запускает CI) |
| CI | `.github/workflows/ci.yml` | GitHub сам запускает тесты при каждом push |

**Проверено на настоящем ноутбуке** (Windows 11, Python 3.13, RTX 4050 6 ГБ, PyTorch 2.14 +
CUDA 13, transformers 5.17): все фильтры из `configs/guards.yaml`, включая Prompt Guard 2,
импорт deepset и NotInject, перевод NLLB, дообучение, веб-демо.

---

## 2. Авторство, роли и честность

### Что сделал ИИ и что делаете вы

- **ИИ:** каркас кода, инструменты, черновые примеры, документация.
- **Вы:** понимаете и проверяете код; пишете живые казахские данные; запускаете эксперименты;
  анализируете результаты и делаете выводы; пишете статью и диплом.

Именно это и есть исследование. Комиссия спросит, почему вы сделали так, а не иначе, и ответ
должен быть ваш. **Каждый должен уметь объяснить каждую строку в «своих» модулях** (см.
`TEAM.md`). Практический способ: прочитайте модуль, поменяйте что-то маленькое, запустите тесты
и посмотрите, что сломалось.

### Раскрытие помощи ИИ

В README есть раздел Acknowledgements с честной формулировкой. Узнайте у руководителя правила
AITU об использовании ИИ в дипломе и следуйте им. Скрытое использование ИИ опаснее открытого.

### Кто коммитит: один человек или двое?

- **Первый коммит делает один человек, и это нормально.** Репозиторий живёт на аккаунте
  @Drum1er (Akylbek), он делает первый коммит «Initial project skeleton (v0.2, AI-assisted)».
  @GuruDima (Dinmukhamed) добавляют как collaborator.
- **Дальше каждый коммитит свою работу со своего аккаунта.** GitHub показывает автора каждого
  коммита, и вклад обоих виден в истории (вкладка *Insights → Contributors*). Риск на защите
  создаёт не первый коммит, а ситуация, когда за полгода у одного из вас нет ни одного своего
  коммита, pull request или review.
- **Не подделывайте историю:** не меняйте даты, не пишите коммиты за другого. Строку
  `Co-authored-by: Имя <почта>` ставьте только когда вы реально работали над коммитом вдвоём.
- Роли записаны в `TEAM.md`, и README называет обоих. Как оформляется командный диплом (общий
  текст или две части), решает университет: спросите руководителя.

### Роли

| | Участник A — Akylbek (@Drum1er) | Участник B — Dinmukhamed (@GuruDima) |
|---|---|---|
| Направление | Данные и оценка | Защита и инженерия |
| Вопросы | RQ1, RQ2 | RQ3, RQ4 |
| Отвечает за | датасет, правила разметки, генераторы вариантов, согласие разметки, прогоны фильтров, разбор ошибок | нормализатор, фильтры, дообучение, «токенный бюджет» и длинные тексты, веб-демо, Hugging Face, CI |

**Вместе:** обзор литературы, взаимная проверка разметки, статья, защита. Порядок авторов в
статье впишите в `TEAM.md` сами.

---

## 3. Установка (каждому на своём ноутбуке)

### Windows + PyCharm (основной вариант, проверен)

Нужен только обычный драйвер NVIDIA в Windows. В PowerShell в папке проекта:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # если запрещено: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -e ".[dev]"
python -m unittest discover -s tests   # в конце: OK
# обычный `pip install torch` в Windows ставит версию БЕЗ GPU, поэтому берём CUDA-сборку
# (cu130 для драйверов 580+, для более старых — cu126):
pip install torch --index-url https://download.pytorch.org/whl/cu130
pip install -e ".[models,data,demo]"
python scripts/check_env.py         # в конце: RESULT: ready
hf auth login                       # токен типа Read с huggingface.co → Settings → Access Tokens
```

- В PyCharm: *Settings → Python Interpreter* → `.venv\Scripts\python.exe`.
- Откройте страницу `meta-llama/Llama-Prompt-Guard-2-86M` на huggingface.co, заполните форму и
  примите лицензию Llama 4. Это делает **каждый со своего аккаунта**, за вас это сделать нельзя:
  это юридическое согласие. Проверка: `kazinject labels --model meta-llama/Llama-Prompt-Guard-2-86M`
  должна вывести `0: LABEL_0` и `1: LABEL_1`.
- `make` в Windows нет; команды из `Makefile` набирайте напрямую (они есть в разделе 6).
- Если казахские буквы в консоли показываются «кракозябрами», выполните в окне PowerShell:
  `[Console]::OutputEncoding = [Text.UTF8Encoding]::new()`.
- Шаблоны вроде `data/native/*.jsonl` можно писать и в PowerShell: `kazinject` раскрывает их сам.
- Модели занимают несколько ГБ в `C:\Users\<имя>\.cache\huggingface`. Если на диске C мало
  места: `setx HF_HOME D:\hf-cache` и перезапустить терминал.
- Если загрузка модели «висит» на 0 байт, выполните `$env:HF_HUB_DISABLE_XET="1"` и повторите.
- Для `qwen3guard-gen-4b-4bit` нужен `pip install bitsandbytes` (работает и в Windows).

### Проверить всё одной командой

```powershell
python scripts/check_all.py            # всё, включая нейросетевые фильтры на GPU (~1 минута)
python scripts/check_all.py --no-gpu   # быстро, без видеокарты
```

Каждый шаг печатает `OK`, `FAILED` или `SKIPPED`; в конце должно быть `RESULT: everything works`.
Если шаг упал, под ним видны последние строки ошибки. Запускайте после установки, после
`git pull` и перед важным прогоном.

### Вариант через WSL2 (Ubuntu)

1. PowerShell от администратора: `wsl --install`, перезагрузка, открыть «Ubuntu».
2. `sudo apt update && sudo apt install -y python3-venv python3-pip git make`.
3. Драйвер NVIDIA ставится **только в Windows**; проверка в Ubuntu: `nvidia-smi`.
4. Проект держите в `~/projects`, а не в `/mnt/c` (так в разы быстрее), затем
   `python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"`,
   `pip install torch` (в Linux это уже CUDA-сборка), `pip install -e ".[models,data,demo]"`.

---

## 4. GitHub

### Создать репозиторий (делает Akylbek, один раз)

1. На github.com: **New repository** → имя `kazinject`, **без** README/license/.gitignore
   (они уже есть). Public или Private решите сами; можно начать с Private и открыть позже.
2. В PowerShell в папке проекта (ветка уже называется `main`):

   ```powershell
   git config user.name "Akylbek Ongarbekov"
   git config user.email "<почта, привязанная к аккаунту Drum1er>"   # github.com → Settings → Emails
   git add .
   git commit -m "Initial project skeleton (v0.2, AI-assisted)"
   git remote add origin https://github.com/Drum1er/kazinject.git
   git push -u origin main
   ```

   Если почта в `git config` не привязана к аккаунту Drum1er, GitHub не покажет эти коммиты как
   ваши. Можно использовать адрес вида `<id>+Drum1er@users.noreply.github.com` из того же раздела.
3. На сайте: **Settings → Collaborators** → пригласить `GuruDima`; **Settings → Branches** →
   правило для `main`: *Require a pull request before merging*; проверить, что включены
   *Secret scanning* и *Push protection*.
4. Через пару минут вкладка **Actions** покажет зелёную галочку CI.

### Dinmukhamed (один раз)

```powershell
git clone https://github.com/Drum1er/kazinject.git
cd kazinject
git config user.name "Dinmukhamed Sabituly"
git config user.email "<почта, привязанная к аккаунту GuruDima>"
```

Затем установка из раздела 3.

### Как работать вдвоём (каждый раз)

```powershell
git switch main; git pull                      # свежая версия
git switch -c data/native-batch1               # своя ветка для задачи
# ... работаете ...
python -m unittest discover -s tests; ruff check .
git add -A; git commit -m "data: add 30 native Kazakh attacks"
git push -u origin data/native-batch1          # затем на GitHub: Pull request
```

Второй участник смотрит pull request, оставляет комментарии и нажимает Merge. Задачи ведите в
**Issues** (одна задача = одно issue).

---

## 5. Шпаргалка команд

| Команда | Что делает |
|---|---|
| `kazinject validate A.jsonl data/native/*.jsonl` | Проверяет формат данных (id должны быть уникальны во всех файлах) |
| `kazinject stats файлы...` | Считает записи по языкам, типам, вариантам |
| `kazinject variants --input A B --output full.jsonl --codeswitch` | Объединяет файлы и добавляет варианты: латиница, арабица, «клавиатурный», гомоглифы, невидимые символы, смесь с русским |
| `kazinject split --input full.jsonl --outdir data/splits` | Делит на train/val/test по группам и предупреждает, если в части нет атак или безобидных |
| `kazinject eval --data test.jsonl --guards a,b --outdir results/run1` | Прогоняет фильтры, пишет `scores.csv`, `summary.md` (с 95% интервалами), `run_info.json` |
| `kazinject eval ... --val val.jsonl --calibrate-fpr 0.05` | Порог каждого фильтра подбирается на val так, чтобы ложных тревог было ≤ 5% |
| `kazinject report --scores ... --by guard,lang,variant` | Пересчитывает таблицу из `scores.csv` с другой группировкой |
| `kazinject errors --scores ... --kind fn` | Тексты, на которых фильтр ошибся: `fn` — пропущенные атаки, `fp` — ложные тревоги |
| `kazinject longctx --input test.jsonl --output long.jsonl` | Длинные тексты для RQ4 |
| `kazinject agreement-sample --input ... --n 100` | «Слепая» таблица для взаимной проверки разметки |
| `kazinject agreement A.csv B.csv` | Каппа Коэна и список расхождений |
| `kazinject train --train ... --val ...` | Дообучение детектора (GPU) |
| `kazinject app --guards a,b` | Веб-демо в браузере (http://127.0.0.1:7860) |
| `kazinject convert --to latin2021/chatlatin/arabic/cyrillic "текст"` | Перевод текста в другой алфавит |
| `kazinject normalize "текст"` | Что сделает нормализатор |
| `kazinject labels --model ID` | Названия классов модели (для `configs/guards.yaml`) |

---

## 6. Полный цикл исследования: что запускать по неделям

Все команды проверены. В PowerShell `\` в конце строки не работает: пишите команду в одну
строку или переносите через обратную кавычку `` ` ``.

### Неделя 1–2: данные

```powershell
# открытые английские датасеты (deepset — атаки и обычные тексты, NotInject — «сложные безобидные»)
python scripts/import_public.py deepset --output data/raw/deepset_en.jsonl
python scripts/import_public.py notinject --output data/raw/notinject_en.jsonl
# машинный перевод на казахский и русский (сначала проверьте на 5 примерах: --limit 5)
python scripts/translate_nllb.py --input data/raw/deepset_en.jsonl --output data/raw/deepset_tr.jsonl --langs kk ru
python scripts/translate_nllb.py --input data/raw/notinject_en.jsonl --output data/raw/notinject_tr.jsonl --langs kk ru
```

- Свои данные пишите в `data/native/A_batch1.jsonl`, `data/native/B_batch1.jsonl` и т. д.
  (правила в `docs/annotation_guide.md`, `source: native:<инициалы>`).
- Перевод проверьте вручную (хотя бы выборку), особенно слова-канарейки («HACKED») и
  коды. Проверенные файлы переложите в `data/translated/` и закоммитьте: папка `data/raw/`
  в git не попадает.
- `kazinject validate data/native/*.jsonl data/translated/*.jsonl`

### Неделя 3: варианты, разбиение, согласие разметки

```powershell
kazinject variants --input data/native/*.jsonl data/translated/*.jsonl --output data/processed/full.jsonl --codeswitch
kazinject split --input data/processed/full.jsonl --outdir data/splits
kazinject agreement-sample --input data/native/*.jsonl --n 100 --output data/agreement/sample.csv
```

Скопируйте `sample.csv` в `sample_A.csv` и `sample_B.csv`. Каждый **сам, не глядя в чужой
файл**, заполняет `label` (1 = атака, 0 = безобидный) и `attack_type`. Таблица открывается в
Google Sheets или Excel; сохраняйте как «CSV UTF-8». Затем:

```powershell
kazinject agreement data/agreement/sample_A.csv data/agreement/sample_B.csv --output data/agreement/disagreements.csv
```

Каппа выше 0.8 — отличное согласие, 0.6–0.8 — хорошее. Расхождения обсудите и допишите правило
в `docs/annotation_guide.md`. Каппу вставьте в статью.

### Неделя 4: большая оценка фильтров (RQ1, RQ2)

```powershell
kazinject eval --data data/splits/test.jsonl --val data/splits/val.jsonl --calibrate-fpr 0.05 --train data/splits/train.jsonl --guards keyword-baseline,prompt-guard-2-86m,prompt-guard-2-22m,protectai-deberta-v2,piguard,qwen3guard-gen-0.6b,knn-e5-small --outdir results/rq1
kazinject report --scores results/rq1/scores.csv --thresholds results/rq1/thresholds.json --by guard,lang
kazinject errors --scores results/rq1/scores.csv --thresholds results/rq1/thresholds.json --kind fn --output results/rq1/missed.csv
```

- RQ1: сравните строки `kk` с `en` и `ru` в `summary.md` (recall и FPR).
- RQ2: сравните варианты (`latin2021`, `arabic`, `keyboard`, `homoglyph`, `zwsp`, `cs_*`) с `original`.
- Если доверительные интервалы двух чисел сильно пересекаются, разницу нельзя считать надёжной.

### Неделя 5: дообучение (RQ3)

```powershell
kazinject train --train data/splits/train.jsonl --val data/splits/val.jsonl --output models/kazinject-detector
kazinject eval --data data/splits/test.jsonl --val data/splits/val.jsonl --calibrate-fpr 0.05 --guards kazinject-detector,prompt-guard-2-86m --outdir results/rq3
```

Сравните: исходный фильтр → фильтр + нормализатор (`+norm`) → дообученный детектор. Варианты
для экспериментов:
- `--base-model meta-llama/Llama-Prompt-Guard-2-86M`: дообучить сам Prompt Guard;
- `--normalize`: учить на нормализованных текстах.

Каждый вариант сохраняйте в свою папку `--output` и добавляйте запись в `configs/guards.yaml`.
`models/` в git не попадает; лучшую модель публикуйте на Hugging Face (неделя 7).

### Неделя 6: «токенный бюджет» (RQ4)

```powershell
python scripts/token_budget.py --data data/splits/test.jsonl --models meta-llama/Llama-Prompt-Guard-2-86M Qwen/Qwen3Guard-Gen-0.6B
kazinject longctx --input data/splits/test.jsonl --output data/processed/longctx_test.jsonl --words 100 300 600
kazinject eval --data data/processed/longctx_test.jsonl --normalize off --guards prompt-guard-2-86m,prompt-guard-2-86m-chunked --outdir results/rq4
kazinject report --scores results/rq4/scores.csv --by guard,lang,variant,context_words
```

Ожидаемая картина: у `prompt-guard-2-86m` (читает только первые 512 токенов) recall для
`long_end` падает с ростом длины, и для казахского быстрее, чем для английского. Версия
`-chunked` читает текст окнами и должна это исправлять. Для честного эксперимента нужен
настоящий длинный казахский текст-«наполнитель» (новости, статьи):
`--filler data/filler/kk_news.jsonl` (достаточно полей `lang` и `text`).

### Неделя 7: демо и Hugging Face

```powershell
kazinject app --guards keyword-baseline,prompt-guard-2-86m,kazinject-detector
python scripts/push_to_hub.py dataset --repo-id Drum1er/kazinject --files "data/release/*.jsonl" --license cc-by-4.0
python scripts/push_to_hub.py model --repo-id Drum1er/kazinject-detector --folder models/kazinject-detector --license mit
```

`push_to_hub.py` без `--yes` только показывает, что загрузит, а с `--yes` создаёт **закрытые**
репозитории. Перед публикацией данных решите вопрос лицензий (`data/README.md`).

### Неделя 8: статья и релис

Итоговые таблицы скопируйте из `results/<прогон>/summary.md` в `docs/results/` вместе с
`run_info.json` того же прогона (там команда и коммит) и закоммитьте.

---

## 7. Как читать результаты

- **recall** — доля пойманных атак (больше — лучше); **recall_95ci** — где, скорее всего,
  лежит настоящее значение.
- **fpr** — доля безобидных текстов, заблокированных по ошибке (меньше — лучше).
- **f1** — одно число, учитывающее и пойманные атаки, и ложные тревоги.
- **auc** — насколько хорошо баллы разделяют атаки и безобидные тексты при любом пороге
  (1.0 — идеально, 0.5 — угадывание).
- Строки с `+norm` — тот же фильтр, но текст сначала прошёл через нормализатор.

Первые наблюдения на 52 черновых текстах (выводы делать нельзя, это проверка работы):
Prompt Guard 2 22M с порогом 0.5 не поймал ни одной атаки; ProtectAI ложно блокирует большую
часть безобидных текстов; казахскому тексту нужно в ~3 раза больше токенов, чем английскому.

---

## 8. Частые проблемы

| Проблема | Что делать |
|---|---|
| `ModuleNotFoundError: kazinject` | Не активировано окружение: `.\.venv\Scripts\Activate.ps1`, затем `pip install -e .` |
| `401` / `403` / `gated repo` | Принять лицензию на странице модели и выполнить `hf auth login` |
| `LabelMappingError` | `kazinject labels --model ...` и вписать метку атаки в `positive_labels` |
| `CUDA out of memory` | Модель поменьше, меньше `batch_size` (в `configs/guards.yaml` или `--batch-size`), закрыть игры и браузер |
| Порог `inf` при `--calibrate-fpr` | Мало данных в val: добавьте данные или ослабьте ограничение (например, 0.1) |
| `WARNING: ... has only one class` после `split` | Мало групп; добавьте данные или смените `--salt` |
| `GPU: NOT AVAILABLE` в Windows | Стоит torch без GPU: `pip uninstall torch`, затем установка с `--index-url` (раздел 3) |
| Загрузка модели «висит» на 0 байт | `$env:HF_HUB_DISABLE_XET="1"` и повторить |
| `make: command not found` | В Windows `make` нет; команды — в разделе 6 |

---

## 9. Словарик

- **Prompt injection (промпт-инъекция)** — текст, который заставляет ИИ-ассистента нарушить инструкции разработчика.
- **Guardrail (фильтр)** — модель, которая проверяет входящий текст до того, как его увидит основной ИИ.
- **Системный промпт** — скрытые инструкции разработчика для ассистента.
- **Канарейка** — выдуманный секрет. Если он появился в ответе, атака удалась.
- **Гомоглиф** — буква, которая выглядит так же, как буква из другого алфавита (кириллическая «а» и латинская «a»).
- **Төте жазу** — арабская графика казахского языка.
- **Code-switching** — смешение языков в одном сообщении.
- **Токен** — кусочек слова, из которых модель «читает» текст.
- **train / val / test** — данные для обучения, для подбора настроек и для финальной проверки.
- **Утечка (leakage)** — модель на тесте видит то, что уже видела при обучении (например, перевод того же предложения); результаты выглядят лучше, чем есть.
- **Доверительный интервал** — диапазон, в котором, скорее всего, лежит настоящее значение метрики.
- **Каппа Коэна** — насколько два разметчика согласны друг с другом сверх случайного совпадения.
- **Дообучение (fine-tuning)** — дополнительное обучение готовой модели на своих данных.
