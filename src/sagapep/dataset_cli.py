"""CLI adapters for the independent dataset lifecycle."""
import json
from pathlib import Path

from .dataset_builder import discover_datasets, generate_dataset
from .dataset_finalize import dataset_status, export_pending, finalize_dataset, import_results
from .dataset_sampling import SamplingConfig
from .docking_repository import DEFAULT_DATABASE


def add_commands(commands):
    for name, description in (
        ('generate', 'Gerar sequências PENDING por Random ou LHS.'),
        ('list', 'Listar datasets gerados e CSVs externos válidos.'),
        ('status', 'Consultar cobertura sem publicar nem registrar envios.'),
        ('export', 'Exportar CSV/FASTA/TXT das sequências ainda não avaliadas.'),
        ('plan', 'Planejar docking do dataset sem exigir experimento AG.'),
        ('import', 'Importar resultados exatos pelo repositório SQLite existente.'),
        ('finalize', 'Publicar dataset completo com referências auditadas.')):
        parser = commands.add_parser('dataset-' + name, help=description)
        parser.add_argument('--root', type=Path, default=Path('data'), help='Raiz para pending/, datasets/ e manifests/.')
        if name == 'list':
            parser.add_argument('--include-duplicates', action='store_true',
                help='Incluir CSVs com apenas duplicatas idênticas, sinalizando a auditoria sem alterar os originais.')
        if name != 'list':
            parser.add_argument('--dataset-id', required=name != 'generate')
        if name in ('status', 'export', 'plan', 'import', 'finalize'):
            parser.add_argument('--database', type=Path, default=DEFAULT_DATABASE)
        if name != 'list':
            parser.add_argument('--protocol', type=Path, help='JSON; obrigatório no primeiro vínculo para avaliação.')
        if name == 'generate':
            parser.add_argument('--method', choices=('lhs', 'random'), required=True)
            parser.add_argument('--preset', choices=('article-296',))
            parser.add_argument('--size', type=int, default=296)
            parser.add_argument('--min-residues', type=int, default=1)
            parser.add_argument('--max-residues', type=int, default=10)
            parser.add_argument('--seed', type=int, default=42)
            parser.add_argument('--allocation', help='JSON de comprimento:quantidade, ex.: {"2":20,"3":20}.')
            parser.add_argument('--max-attempts', type=int, default=1000)
        if name in ('export', 'plan'):
            parser.add_argument('--output', type=Path, required=True, help='Diretório novo para os arquivos exportados.')
        if name == 'import':
            parser.add_argument('--files', type=Path, nargs='+', required=True)
            parser.add_argument('--mapping', type=Path)
            parser.add_argument('--expected-poses', type=int, choices=range(1, 101), metavar='1..100')


def execute(args):
    name = args.module.removeprefix('dataset-')
    if name == 'generate':
        allocation = json.loads(args.allocation) if args.allocation else None
        if allocation is not None:
            if not isinstance(allocation, dict):
                raise ValueError('allocation deve ser um objeto JSON.')
            allocation = {int(k): v for k, v in allocation.items()}
        config = SamplingConfig(method=args.method, preset=args.preset, size=args.size,
            min_residues=args.min_residues, max_residues=args.max_residues, seed=args.seed,
            allocation=allocation, max_attempts=args.max_attempts)
        identifier = args.dataset_id
        if identifier is None:
            from .artifacts import identifier as unique_id
            identifier = unique_id(args.method)
        result = {'output': str(generate_dataset(identifier, config, args.root, protocol=args.protocol))}
    elif name == 'list':
        result = discover_datasets(args.root, include_duplicates=getattr(args, 'include_duplicates', False))
    elif name == 'status':
        result = dataset_status(args.dataset_id, args.root, database=args.database, protocol=args.protocol)
    elif name in ('export', 'plan'):
        result = export_pending(args.dataset_id, args.output, args.root, database=args.database, protocol=args.protocol)
    elif name == 'import':
        from .docking_inputs import expand_docking_inputs
        result = import_results(args.dataset_id, expand_docking_inputs(args.files), args.database, args.root,
            protocol=args.protocol, mapping_path=args.mapping, expected_poses=args.expected_poses)
    else:
        result = {'output': str(finalize_dataset(args.dataset_id, args.database, args.root, protocol=args.protocol))}
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
