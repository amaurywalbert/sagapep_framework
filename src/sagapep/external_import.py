"""Conservative docking import. Never infer peptide identity from a filename."""
from __future__ import annotations

from io import StringIO
from pathlib import Path, PurePosixPath
import re
import tarfile

import numpy as np
import pandas as pd

from .descriptors import AMINO_ACIDS

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
MAX_MEMBER_BYTES = 20 * 1024 * 1024
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024


def read_csv(path) -> pd.DataFrame:
    return pd.read_csv(path, keep_default_na=False, float_precision="round_trip")


def _raw_scores(text: str, suffix: str, mapping: dict) -> pd.DataFrame:
    if suffix == ".out":
        # Only an explicitly labelled two-column table is unambiguous.
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        header = next((i for i, line in enumerate(lines)
                       if re.fullmatch(r"#?\s*rank[\s,]+(?:docking[_ ]score|score)", line, re.I)), None)
        if header is None:
            raise ValueError("Formato .out desconhecido; forneça CSV rank,docking_score com mapeamento.")
        rows = []
        for line in lines[header + 1:]:
            if line.startswith("#"):
                continue
            match = re.fullmatch(rf"(\d+)[\s,]+({NUMBER})", line)
            if not match:
                raise ValueError(f"Linha .out não interpretável: {line[:80]}")
            rows.append({"rank": int(match[1]), "docking_score": float(match[2])})
        return pd.DataFrame(rows)
    if suffix == ".pdb":
        # Coordinates alone do not identify the scored chain or scoring function.
        scores = re.findall(rf"^REMARK\s+(?:\d+\s+)?DOCKING[_ ]SCORE\s*[:=]?\s*({NUMBER})\s*$", text, re.M | re.I)
        ranks = re.findall(r"^REMARK\s+(?:\d+\s+)?RANK\s*[:=]?\s*(\d+)\s*$", text, re.M | re.I)
        if len(scores) != 1 or len(ranks) > 1:
            raise ValueError("PDB exige um DOCKING SCORE explícito; converta formatos ambíguos para CSV.")
        rank = int(ranks[0]) if ranks else mapping.get("rank", "")
        if ranks and str(mapping.get("rank", "")) not in {"", str(rank)}:
            raise ValueError("Rank do PDB diverge do mapeamento.")
        if rank == "":
            raise ValueError("Rank ausente no PDB e no mapeamento.")
        return pd.DataFrame([{"rank": rank, "docking_score": float(scores[0])}])
    raise ValueError("Formato de docking não suportado.")


def import_poses(paths, *, mapping_path=None, expected_poses=None) -> tuple[pd.DataFrame, list[str]]:
    mapping = read_csv(mapping_path) if mapping_path else pd.DataFrame()
    if mapping_path and ("peptide" not in mapping or not ({"source", "peptide_id"} & set(mapping))):
        raise ValueError("Mapeamento exige peptide e source ou peptide_id.")
    if expected_poses is not None and not 1 <= expected_poses <= 100:
        raise ValueError("expected_poses deve estar entre 1 e 100.")
    frames, warnings = [], []

    def mapped(key, column):
        if column not in mapping:
            raise ValueError(f"Mapeamento {column} ausente para {key}.")
        matches = mapping.loc[mapping[column].eq(key)]
        if len(matches) != 1:
            raise ValueError(f"Correspondência única no mapeamento exigida: {key}")
        return matches.iloc[0].to_dict()

    def consume(content, suffix, source):
        if suffix == ".csv":
            frame = read_csv(StringIO(content))
            if "sequence" in frame and "peptide" not in frame:
                frame = frame.rename(columns={"sequence": "peptide"})
            if "peptide" not in frame:
                if "peptide_id" not in frame:
                    raise ValueError("CSV exige peptide/sequence ou peptide_id com mapeamento.")
                frame["peptide"] = [mapped(key, "peptide_id")["peptide"] for key in frame.peptide_id]
            elif "peptide_id" in frame and mapping_path:
                for row in frame.itertuples():
                    if mapped(row.peptide_id, "peptide_id")["peptide"] != row.peptide:
                        raise ValueError("Sequência do CSV diverge do mapeamento.")
            if "rank" not in frame:
                if frame.peptide.duplicated().any():
                    raise ValueError("Múltiplas poses exigem ranks explícitos.")
                frame["rank"] = 1
        else:
            identity = mapped(source, "source")
            frame = _raw_scores(content, suffix, identity)
            for key in ("peptide", "model_id", "experiment_id", "expected_poses"):
                if identity.get(key, "") != "":
                    frame[key] = identity[key]
        if frame.empty:
            raise ValueError(f"Nenhuma pose em {source}.")
        frame["source"] = source
        frames.append(frame)

    for supplied in paths:
        path = Path(supplied).resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        if path.name.endswith(".tar.gz"):
            total, found = 0, False
            with tarfile.open(path, "r:gz") as archive:
                for index, member in enumerate(archive):
                    name = PurePosixPath(member.name)
                    if (index >= 5000 or name.is_absolute() or ".." in name.parts
                            or "\\" in member.name or ":" in member.name
                            or not (member.isfile() or member.isdir())):
                        raise ValueError("Pacote contém caminho, link ou tipo inseguro.")
                    if member.isdir():
                        continue
                    total += member.size
                    if member.size > MAX_MEMBER_BYTES or total > MAX_ARCHIVE_BYTES:
                        raise ValueError("Pacote excede o limite de leitura segura.")
                    if name.suffix.lower() in {".csv", ".out", ".pdb"}:
                        source = f"{path}!{member.name}"
                        # Read in memory; never extract or execute package contents.
                        with archive.extractfile(member) as stream:
                            consume(stream.read().decode("utf-8-sig"), name.suffix.lower(), source)
                        found = True
            if not found:
                raise ValueError("Pacote sem saídas interpretáveis.")
        else:
            if path.stat().st_size > MAX_MEMBER_BYTES:
                raise ValueError("Arquivo excede o limite de leitura segura.")
            consume(path.read_text(encoding="utf-8-sig"), path.suffix.lower(), str(path))
    if not frames:
        raise ValueError("Forneça ao menos um arquivo externo.")
    poses = pd.concat(frames, ignore_index=True).fillna("")
    if not {"peptide", "rank", "docking_score"} <= set(poses):
        raise ValueError("Poses exigem peptide, rank e docking_score.")
    if any(not isinstance(s, str) or len(s) < 2 or set(s) - set(AMINO_ACIDS) for s in poses.peptide):
        raise ValueError("Sequências devem corresponder exatamente ao alfabeto canônico em maiúsculas.")
    for column in ("rank", "docking_score"):
        poses[column] = pd.to_numeric(poses[column], errors="coerce")
        if not np.isfinite(poses[column].to_numpy(float)).all():
            raise ValueError(f"{column} contém valores inválidos.")
    if ((poses['rank'] % 1 != 0) | ~poses['rank'].between(1, 100)).any():
        raise ValueError("Rank deve ser inteiro entre 1 e 100.")
    poses['rank'] = poses['rank'].astype(int)
    if poses.duplicated(["peptide", "rank"]).any():
        raise ValueError("Pose duplicada (peptide, rank); resultados conflitantes não são agregados.")
    for peptide, group in poses.groupby("peptide", sort=False):
        if sorted(group['rank']) != list(range(1, len(group) + 1)):
            raise ValueError(f"Ranks ausentes ou descontínuos: {peptide}")
        expected = expected_poses
        if "expected_poses" in group:
            declared = set(group.expected_poses.astype(str)) - {""}
            if len(declared) > 1:
                raise ValueError(f"Contagens declaradas divergentes: {peptide}")
            if declared:
                value = float(next(iter(declared)))
                if not np.isfinite(value) or value % 1 or not 1 <= value <= 100:
                    raise ValueError("expected_poses inválido.")
                if expected is not None and expected != int(value):
                    raise ValueError("Contagem declarada diverge de expected_poses.")
                expected = int(value)
        if expected is not None and len(group) != expected:
            raise ValueError(f"Número de poses divergente para {peptide}: {len(group)} != {expected}")
        if len(group) < 100 and expected is None:
            warnings.append(f"{peptide}: {len(group)} poses disponíveis; total esperado não informado.")
        for column in ("model_id", "experiment_id", "method", "scoring_function"):
            if column in group and group[column].nunique() > 1:
                raise ValueError(f"{column} divergente entre poses de {peptide}.")
    return poses.sort_values(["peptide", "rank"], kind="stable"), warnings
