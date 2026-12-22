# Changelog

All notable changes to this project are documented here. The project follows Semantic Versioning.

## [1.2.0] - 2026-12-23

### Added

- Frozen package versions of the ML environment (`environment/ml-benchmark.lock.txt`, Python 3.11.15).
- Clean-environment reproduction guide (`docs/REPRODUCE_RU.md`) covering stages 01-12 and the re-analysis.
- Expression re-analysis scripts: run-level pseudobulk from STARsolo UMI counts, recount and paired calibration
  of two runs quantified with a different index, VAR/EXP/combined benchmark and C-sensitivity of the L2 model.

### Fixed

- The previous expression branch used the variant gene-burden table instead of UMI-based expression;
  expression features are now rebuilt from `Solo.out/Gene/filtered`.

## [1.1.0] - 2026-09-04

### Added

- Group-aware GSM leave-one-group-out validation and exact grouped permutation testing.
- Training-only recurrent-locus sensitivity analysis to audit feature-selection leakage.
- Three-design model benchmarking for mutation-derived, expression, and combined feature spaces.
- Main-agent orchestration, stage review artifacts, watchdog support, and improved Flask monitoring.
- Russian end-to-end usage guide with full-cohort and lightweight paired-FASTQ smoke workflows.

### Fixed

- STARsolo no longer receives duplicate `--outTmpDir` arguments.
- STARsolo outputs are written under the correct per-sample directory.
- Stage 02 now rejects missing or empty BAM, BAI, matrix, barcode, or feature artifacts.
- Stages 03 and 08 preserve the SRR sample identifier for nested STARsolo BAM files.
- Stage 04 reads only final `*.filtered.vcf` files and no longer counts intermediate VCFs as additional samples.

### Known limitations

- Classification and correlation are not statistically defined for a one-sample smoke dataset.
- The current final collector does not yet generate standalone Materials and Methods HTML and Results HTML.
- External cohort validation remains required before clinical or biomarker claims.

## [1.0.0] - 2026-01-31

### Added

- Twelve-stage expression and RNA-derived variant workflow.
- Stage status UI, cluster-level cellSNP aggregation, and preflight documentation.

### Fixed

- Initial WSL invocation, path resolution, and STARsolo temporary-directory handling.
