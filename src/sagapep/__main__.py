"""Interface de linha de comando do framework."""

from __future__ import annotations

import argparse
from pathlib import Path

from .experiment import run_reproduction
from .ga import GAConfig


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa o experimento SAGAPEP de forma auditável.")
    parser.add_argument("--data", type=Path, default=Path("data/base_uesb.csv"), help="CSV com sequência e score de docking.")
    parser.add_argument("--output", type=Path, default=Path("results/reproduction"), help="Diretório para resultados novos.")
    parser.add_argument("--runs", type=int, default=10, help="Execuções do AG por configuração (padrão: 10).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skip-cv", action="store_true", help="Pula a CV e a seleção por RMSE; útil apenas para teste rápido.")
    parser.add_argument("--generations", type=int, default=50)
    args = parser.parse_args()
    if args.runs < 1 or args.generations < 1:
        parser.error("--runs e --generations devem ser positivos.")
    outputs = run_reproduction(
        args.data,
        args.output,
        runs=args.runs,
        seed=args.seed,
        include_cv=not args.skip_cv,
        ga_config=GAConfig(generations=args.generations),
    )
    print(f"Concluído. Relatório: {outputs['report']}")


if __name__ == "__main__":
    main()
