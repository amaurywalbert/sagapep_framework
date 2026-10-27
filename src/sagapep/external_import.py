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


def _hpepdock_scores(text: str, *, min_residues=2) -> pd.DataFrame | None:
    """Parse explicit native identities; None delegates to the legacy parser."""
    lines = [(number, line.split()) for number, line in enumerate(text.splitlines(), 1) if line.strip()]
    if not lines:
        return None
    if not any(len(fields) == 5 or (fields and fields[0].isdigit()) for _, fields in lines):
        return None
    # A labelled table belongs to the original, two-column import contract.
    if any(re.fullmatch(r"#?\s*rank[\s,]+(?:docking[_ ]score|score)", line.strip(), re.I)
           for line in text.splitlines()):
        return None
    rows = []
    for number, fields in lines:
        if len(fields) != 5:
            raise ValueError(f"HPEPDOCK linha {number}: esperadas cinco colunas; registro truncado ou inválido.")
        peptide_id, rank, ligand, score, sequence = fields
        if not re.fullmatch(r"[1-9]\d*", peptide_id) or not re.fullmatch(r"[1-9]\d*", rank):
            raise ValueError(f"HPEPDOCK linha {number}: identificador/rank deve ser inteiro positivo.")
        if not 1 <= int(rank) <= 100:
            raise ValueError(f"HPEPDOCK linha {number}: rank fora de 1–100.")
        if len(sequence) < min_residues or set(sequence) - set(AMINO_ACIDS):
            raise ValueError(f"HPEPDOCK linha {number}: sequência não canônica.")
        if not re.fullmatch(NUMBER, score) or not np.isfinite(float(score)):
            raise ValueError(f"HPEPDOCK linha {number}: score inválido ou não finito.")
        if not ligand.lower().endswith(".pdb"):
            raise ValueError(f"HPEPDOCK linha {number}: nome do ligante deve identificar um PDB.")
        match = re.fullmatch(r"peptide_(\d+)\.pdb", ligand, re.I)
        if match and int(match[1]) != int(peptide_id):
            raise ValueError(f"HPEPDOCK linha {number}: ligante {ligand} diverge do identificador {peptide_id}.")
        rows.append({"hpepdock_peptide_id": int(peptide_id), "rank": int(rank),
            "ligand_file": ligand, "docking_score": float(score), "peptide": sequence,
            "method": "HPEPDOCK", "scoring_function": "ITScore"})
    frame = pd.DataFrame(rows)
    for peptide_id, group in frame.groupby("hpepdock_peptide_id", sort=False):
        if group.peptide.nunique() != 1 or group.ligand_file.nunique() != 1:
            raise ValueError(f"HPEPDOCK identificador {peptide_id}: sequência ou ligante divergente entre poses.")
        if sorted(group['rank']) != list(range(1, len(group) + 1)):
            raise ValueError(f"HPEPDOCK identificador {peptide_id}: ranks duplicados, ausentes ou descontínuos.")
    if frame.duplicated(["peptide", "rank"]).any():
        raise ValueError("HPEPDOCK: pose duplicada (job, peptide, rank), inclusive entre identificadores.")
    if frame.groupby("ligand_file").hpepdock_peptide_id.nunique().gt(1).any():
        raise ValueError("HPEPDOCK: um ligante está associado a identificadores diferentes.")
    return frame


def _archive_frames(path: Path, consume, audit, warnings, *, min_residues=2):
    """Choose native score tables before considering structural files."""
    try:
        with tarfile.open(path, "r:gz") as archive:
            members, names, total = [], set(), 0
            for index, member in enumerate(archive):
                name = PurePosixPath(member.name)
                if (index >= 5000 or name.is_absolute() or ".." in name.parts
                        or "\\" in member.name or ":" in member.name
                        or not (member.isfile() or member.isdir()) or member.issparse()):
                    raise ValueError("Pacote contém caminho, link ou tipo inseguro.")
                if name.as_posix() in names:
                    raise ValueError(f"Pacote contém nome de membro duplicado: {member.name}")
                names.add(name.as_posix())
                if member.isdir():
                    continue
                total += member.size
                if member.size > MAX_MEMBER_BYTES or total > MAX_ARCHIVE_BYTES:
                    raise ValueError("Pacote excede o limite de leitura segura.")
                members.append(member)
            # Validate gzip EOF/CRC too; tar iteration stops at its end markers.
            while archive.fileobj.read(1024 * 1024):
                if archive.fileobj.tell() > MAX_ARCHIVE_BYTES + 5000 * 1024 + 10240:
                    raise ValueError("Pacote excede o limite de leitura segura.")
            native, other = {}, []
            for member in members:
                name = PurePosixPath(member.name)
                if name.suffix.lower() != ".out":
                    continue
                with archive.extractfile(member) as stream:
                    content = stream.read().decode("utf-8-sig")
                try:
                    frame = _hpepdock_scores(content, min_residues=min_residues)
                except ValueError as error:
                    raise ValueError(f"{member.name}: {error}") from error
                if frame is None:
                    other.append(member.name)
                else:
                    native.setdefault(name.parent.as_posix(), []).append((member, frame))
            if native:
                used, redundant = set(), []
                for directory, tables in sorted(native.items()):
                    tables.sort(key=lambda item: (PurePosixPath(item[0].name).name.lower() != "hpepdock_all.out", item[0].name))
                    member, frame = tables[0]
                    canonical = frame.sort_values(["hpepdock_peptide_id", "rank"]).reset_index(drop=True)
                    for equivalent, alternate in tables[1:]:
                        normalized = alternate.sort_values(["hpepdock_peptide_id", "rank"]).reset_index(drop=True)
                        if not canonical.equals(normalized):
                            raise ValueError(f"Saídas HPEPDOCK divergentes: {member.name} e {equivalent.name}.")
                        redundant.append(equivalent.name)
                    if any(PurePosixPath(name).parent.as_posix() == directory
                           and PurePosixPath(name).name.lower().startswith("hpepdock") for name in other):
                        raise ValueError(f"Saída HPEPDOCK não interpretável no job {directory}.")
                    source = f"{path}!{member.name}"
                    consume(None, ".out", source, native=frame, job_id="" if directory == "." else PurePosixPath(directory).name)
                    used.add(member.name)
                ignored = [member.name for member in members if member.name not in used and member.name not in redundant]
                audit.append({"source": str(path), "format": "hpepdock_archive",
                    "score_files": sorted(used), "redundant_score_files": redundant, "ignored_files": ignored,
                    "jobs": len(native), "peptides": sum(tables[0][1].peptide.nunique() for tables in native.values()),
                    "poses": sum(len(tables[0][1]) for tables in native.values())})
                warnings.append(f"{path.name}: HPEPDOCK/ITScore; {audit[-1]['peptides']} peptídeos, {audit[-1]['poses']} poses; "
                                f"{len(redundant)} .out redundante(s) e {len(ignored)} arquivo(s) ignorado(s); consulte import_audit.")
                return
            # Preserve mapped OUT/PDB and structured CSV packages from v0.3.0.
            found = False
            for member in members:
                suffix = PurePosixPath(member.name).suffix.lower()
                if suffix in {".csv", ".out", ".pdb"}:
                    with archive.extractfile(member) as stream:
                        consume(stream.read().decode("utf-8-sig"), suffix, f"{path}!{member.name}")
                    found = True
            if not found:
                raise ValueError("Pacote sem .out interpretável ou CSV/PDB com mapeamento; não é possível inferir scores de estruturas.")
    except (tarfile.TarError, EOFError, OSError, UnicodeError) as error:
        raise ValueError(f"Pacote HPEPDOCK malformado ou ilegível ({path.name}): {error}") from error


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


def import_poses(paths, *, mapping_path=None, expected_poses=None, separate_jobs=False, min_residues=2) -> tuple[pd.DataFrame, list[str]]:
    if type(min_residues) is not int or min_residues not in (1, 2):
        raise ValueError('min_residues deve ser 1 ou 2.')
    mapping = read_csv(mapping_path) if mapping_path else pd.DataFrame()
    if mapping_path and ("peptide" not in mapping or not ({"source", "peptide_id"} & set(mapping))):
        raise ValueError("Mapeamento exige peptide e source ou peptide_id.")
    if expected_poses is not None and not 1 <= expected_poses <= 100:
        raise ValueError("expected_poses deve estar entre 1 e 100.")
    frames, warnings, audit = [], [], []

    def mapped(key, column):
        if column not in mapping:
            raise ValueError(f"Mapeamento {column} ausente para {key}.")
        matches = mapping.loc[mapping[column].eq(key)]
        if len(matches) != 1:
            raise ValueError(f"Correspondência única no mapeamento exigida: {key}")
        return matches.iloc[0].to_dict()

    def consume(content, suffix, source, *, native=None, job_id=""):
        if native is None and suffix == ".out":
            native = _hpepdock_scores(content, min_residues=min_residues)
        if native is not None:
            frame = native.copy()
            frame["job_id"] = job_id
            # Explicit sequences never inherit a surrogate ID from the package name.
            if "source" in mapping and mapping.source.eq(source).any():
                identity = mapped(source, "source")
                if set(frame.peptide) != {identity["peptide"]}:
                    raise ValueError("Sequências HPEPDOCK divergem do mapeamento de fonte.")
                for key in ("model_id", "experiment_id", "expected_poses"):
                    if identity.get(key, "") != "":
                        frame[key] = identity[key]
        elif suffix == ".csv":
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
            if "peptide_id" in frame and mapping_path:
                for key in ("model_id", "experiment_id", "expected_poses"):
                    inherited = [mapped(identity, "peptide_id").get(key, "") for identity in frame.peptide_id]
                    if key in frame:
                        for explicit, declared in zip(frame[key], inherited):
                            if str(explicit) and str(declared):
                                equal = (float(explicit) == float(declared) if key == "expected_poses"
                                         else str(explicit) == str(declared))
                                if not equal:
                                    raise ValueError(f"{key} do CSV diverge do mapeamento.")
                        frame[key] = [explicit if str(explicit) else declared for explicit, declared in zip(frame[key], inherited)]
                    elif any(str(value) for value in inherited):
                        frame[key] = inherited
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
        audit.append({"source": source, "format": "hpepdock_out" if native is not None else suffix.lstrip("."),
                      "job_id": job_id, "peptides": int(frame.peptide.nunique()), "poses": len(frame)})

    for supplied in paths:
        path = Path(supplied).resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        if re.search(r"\.tar(?:\(\d+\))?\.gz$", path.name, re.I):
            _archive_frames(path, consume, audit, warnings, min_residues=min_residues)
        else:
            if path.stat().st_size > MAX_MEMBER_BYTES:
                raise ValueError("Arquivo excede o limite de leitura segura.")
            consume(path.read_text(encoding="utf-8-sig"), path.suffix.lower(), str(path), job_id=path.parent.name)
    if not frames:
        raise ValueError("Forneça ao menos um arquivo externo.")
    poses = pd.concat(frames, ignore_index=True).fillna("")
    if not {"peptide", "rank", "docking_score"} <= set(poses):
        raise ValueError("Poses exigem peptide, rank e docking_score.")
    if any(not isinstance(s, str) or len(s) < min_residues or set(s) - set(AMINO_ACIDS) for s in poses.peptide):
        raise ValueError("Sequências devem corresponder exatamente ao alfabeto canônico em maiúsculas.")
    for column in ("rank", "docking_score"):
        poses[column] = pd.to_numeric(poses[column], errors="coerce")
        if not np.isfinite(poses[column].to_numpy(float)).all():
            raise ValueError(f"{column} contém valores inválidos.")
    if ((poses['rank'] % 1 != 0) | ~poses['rank'].between(1, 100)).any():
        raise ValueError("Rank deve ser inteiro entre 1 e 100.")
    poses['rank'] = poses['rank'].astype(int)
    if {"job_id", "hpepdock_peptide_id", "ligand_file"} <= set(poses):
        known = poses.loc[poses.job_id.ne("") & poses.hpepdock_peptide_id.ne("")]
        for (job_id, peptide_id), group in known.groupby(["job_id", "hpepdock_peptide_id"], sort=False):
            if group.peptide.nunique() != 1 or group.ligand_file.nunique() != 1:
                raise ValueError(f"HPEPDOCK job {job_id}, identificador {peptide_id}: sequência ou ligante divergente entre arquivos.")
    identity = ["peptide"]
    if separate_jobs:
        # Persistence isolates independent jobs; the direct validation contract stays strict.
        if "job_id" not in poses:
            poses["job_id"] = ""
        identity = ["job_id", "peptide"]
    if poses.duplicated(identity + ["rank"]).any():
        raise ValueError("Pose duplicada (peptide, rank), inclusive entre jobs; valide campanhas sobrepostas separadamente. Resultados não são agregados.")
    for peptide, group in poses.groupby(identity, sort=False):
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
    poses = poses.sort_values(["peptide", "rank"], kind="stable")
    poses.attrs["import_audit"] = audit
    return poses, warnings
