# Воспроизведение результатов диссертации с чистого окружения

Документ описывает порядок повторения расчётов, приведённых в диссертации
А. Д. Куникеева, начиная с пустой рабочей машины.

## 1. Окружение

Биоинформатические стадии 02–03 и 08 требуют Linux или WSL2 (Ubuntu):
STAR, samtools, GATK 4 и cellsnp-lite. Требования к памяти и диску
приведены в `docs/USAGE_RU.md` (раздел 2).

Стадия 07 и повторный анализ выполняются в Python 3.11 с зафиксированными
версиями пакетов:

```bash
python3.11 -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r environment/ml-benchmark.lock.txt
```

## 2. Исходные данные

FASTQ проекта NCBI BioProject PRJNA736095 (14 запусков SRR14762238–SRR14762252,
кроме SRR14762249) поместить в `data/fastq/`, метаданные — в
`data/metadata/metadata.tsv`. Референс GRCh38 и аннотация GTF указываются
в `config/starsolo_config.json` и `config/gatk_config.json`.

## 3. Стадии 01–12

```bash
python scripts/run_agentic_pipeline.py --use-wsl --start-status
```

Каждая стадия проходит предварительную проверку входов, выполнение (код
завершения 0), проверку выходов по `config/agentic_stage_contracts.json` и
решение о переходе. При сбое выполнение останавливается на этой стадии;
повторный запуск начинается с неё же:

```bash
python scripts/run_agentic_pipeline.py --from-stage 03_gatk_call --end-stage 06_gene_burden
```

## 4. Повторный анализ экспрессии и модели (раздел 2.2, таблица 15)

Каталог: `07_ml_control_vs_disease/results/expression_rebuild_2026-12-21/`.

1. `build_pseudobulk.py` — суммирование UMI из `Solo.out/Gene/filtered`
   по клеткам каждого запуска.
2. `recount_umis_from_bam.go`, `merge_requantified.py` — повторный подсчёт
   двух запусков, обработанных другим индексом.
3. `calibrate_and_audit.py` — парная калибровка и сверка с прежней матрицей.
4. `run_expression_benchmark.py --runs 14 --matrix expression_log1p_cpm_calibrated.tsv`
   — VAR, EXP и объединение при SRR-CV, GSM-LOGO и отборе локусов на обучающей
   части; точный тест по 35 разметкам.
5. `c_sensitivity.py` — чувствительность L2-модели к параметру C.

Аргументы `--cache-dir` и `--analysis-dir` указывают на кэш VCF
(`scripts/light_00_cache_vcfs.py`) и на каталог результатов стадий 04–07.

## 5. Проверка

Контрольные суммы SHA-256 ключевых файлов приведены в приложении Е диссертации.
Ожидаемые значения сбалансированной точности L2-модели на 14 запусках
(GSM-LOGO с глобальным отбором / с отбором локусов на обучающей части):
VAR — 0,708 / 0,500; EXP — 0,875 / 0,875; объединение — 0,875 / 0,708.
Оценки SRR-CV в таблице 15 получены стадией 07 (5 блоков × 30 повторов).
