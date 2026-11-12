"""Frozen ESM-2 article profile, with lazy optional dependencies and raw cache."""
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import tempfile
from zipfile import BadZipFile

import numpy as np

from .artifacts import digest, file_digest
from .artifact_names import cache_vector_path, esm2_source_signature
from .descriptors import _validate_sequence

CHECKPOINT = 'facebook/esm2_t6_8M_UR50D'
PROFILE = {
    'profile': 'esm2_vinicius', 'backend': 'huggingface', 'checkpoint': CHECKPOINT,
    'layer': 6, 'layer_output': 'last_hidden_state', 'output_dimension': 320,
    'frozen': True, 'fine_tuning': False, 'max_length': 50,
    'padding': 'max_length', 'truncation': False, 'add_special_tokens': True,
    'pooling': 'sum(last_hidden_state * attention_mask) / sum(attention_mask)',
    'special_tokens': 'include_all_positions_with_attention_mask_1',
    'alphabet': 'ACDEFGHIKLMNPQRSTVWY', 'dtype': 'float32',
    'preprocessing': 'StandardScaler', 'implementation_version': 1,
}


@dataclass(frozen=True)
class ESM2Options:
    device: str = 'cpu'
    batch_size: int = 32
    cache_dir: str = 'storage/esm2_embeddings'
    model_cache_dir: str = 'storage/esm2_weights'
    local_files_only: bool = False

    def __post_init__(self):
        if type(self.batch_size) is not int or self.batch_size < 1:
            raise ValueError('ESM-2 batch_size deve ser inteiro positivo.')
        if not isinstance(self.device, str) or not re.fullmatch(r'cpu|auto|cuda(?::\d+)?', self.device):
            raise ValueError('Dispositivo ESM-2: cpu, auto, cuda ou cuda:N.')
        if type(self.local_files_only) is not bool or not self.cache_dir or not self.model_cache_dir:
            raise ValueError('Cache ESM-2 e local_files_only inválidos.')


def validate_contract(contract):
    if not isinstance(contract, dict) or any(contract.get(k) != v for k, v in PROFILE.items()):
        raise ValueError('Contrato científico esm2_vinicius incompatível.')
    if not re.fullmatch(r'[0-9a-f]{40}', str(contract.get('revision', ''))):
        raise ValueError('ESM-2 exige a revisão efetiva (commit SHA) dos pesos.')
    if contract.get('source_sha256') != esm2_source_signature(Path(__file__)):
        raise ValueError('Implementação ESM-2 mudou; contrato precisa de auditoria.')
    if not isinstance(contract.get('dependencies'), dict) or not contract['dependencies']:
        raise ValueError('Versões ESM-2 ausentes do contrato.')
    return contract


def masked_mean(hidden, attention_mask):
    """Reduce token positions only. Special tokens follow the tokenizer mask."""
    mask = attention_mask.unsqueeze(-1).to(dtype=hidden.dtype)
    return (hidden * mask).sum(dim=1) / mask.sum(dim=1)


class ESM2Extractor:
    def __init__(self, options=None, contract=None):
        self.options = ESM2Options(**(options or {}))
        self.expected_contract = validate_contract(contract) if contract is not None else None
        self._contract = None
        self._model = None

    def _initialize(self):
        if self._contract is not None:
            return
        try:
            import torch
            from transformers import AutoConfig, AutoTokenizer
        except ImportError as error:
            raise ValueError('ESM-2 opcional ausente; instale: python -m pip install -e ".[esm2]"') from error
        self.torch = torch
        self.device = self.options.device
        if self.device == 'auto':
            self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        if self.device.startswith('cuda') and not torch.cuda.is_available():
            raise ValueError('CUDA solicitada para ESM-2, mas indisponível; use cpu.')
        self.device = str(torch.device(self.device))
        kwargs = dict(cache_dir=self.options.model_cache_dir,
                      local_files_only=self.options.local_files_only, trust_remote_code=False)
        requested = self.expected_contract['revision'] if self.expected_contract else 'main'
        config = AutoConfig.from_pretrained(CHECKPOINT, revision=requested, **kwargs)
        revision = getattr(config, '_commit_hash', None)
        if not re.fullmatch(r'[0-9a-f]{40}', str(revision)):
            raise ValueError('Não foi possível resolver a revisão efetiva do checkpoint ESM-2.')
        if config.hidden_size != 320 or config.num_hidden_layers != 6 or config.model_type != 'esm':
            raise ValueError('Checkpoint ESM-2 incompatível: esperados 6 blocos e 320 atributos.')
        self.tokenizer = AutoTokenizer.from_pretrained(CHECKPOINT, revision=revision, **kwargs)
        self._config = config
        dependencies = {name: version(name) for name in ('torch', 'transformers', 'tokenizers', 'numpy', 'huggingface-hub')}
        self._contract = {**PROFILE, 'revision': revision, 'dependencies': dependencies,
                          'source_sha256': esm2_source_signature(Path(__file__))}
        if self.expected_contract is not None and self._contract != self.expected_contract:
            self._contract = None
            raise ValueError('Runtime ESM-2 diverge do contrato persistido (revisão/dependências/extrator). Use o ambiente do treinamento.')

    @property
    def contract(self):
        self._initialize()
        return dict(self._contract)

    @property
    def runtime(self):
        self._initialize()
        return {**asdict(self.options), 'device_used': self.device}

    def _encoder(self):
        if self._model is None:
            from transformers import AutoModel
            self._model = AutoModel.from_pretrained(CHECKPOINT, revision=self.contract['revision'],
                cache_dir=self.options.model_cache_dir, local_files_only=self.options.local_files_only,
                trust_remote_code=False, config=self._config, add_pooling_layer=False,
                torch_dtype=self.torch.float32)
            self._model.requires_grad_(False)
            self._model.to(self.device)
            self._model.eval()
        return self._model

    def _tokens(self, sequences, *, padded):
        return self.tokenizer(sequences, add_special_tokens=True, truncation=False,
            padding='max_length' if padded else False, max_length=50,
            return_attention_mask=True, **({'return_tensors': 'pt'} if padded else {}))

    def transform(self, sequences):
        sequences = [_validate_sequence(s) for s in sequences]
        if not sequences:
            return np.empty((0, 320), dtype=np.float32)
        self._initialize()
        unique = list(dict.fromkeys(sequences))
        # Validate every input, including cache hits, BEFORE running the encoder.
        lengths = self._tokens(unique, padded=False)['input_ids']
        for sequence, tokens in zip(unique, lengths):
            if len(tokens) > 50:
                raise ValueError(f'ESM-2: sequência de {len(sequence)} resíduos tem {len(tokens)} tokens incluindo especiais; limite fixo de 50 tokens, truncamento desabilitado.')
        identity = {**self.contract, 'device_used': self.device}
        root = Path(self.options.cache_dir) / digest(identity)
        root.mkdir(parents=True, exist_ok=True)
        vectors, missing = {}, []
        for sequence in unique:
            key = digest({'sequence': sequence, 'representation': identity})
            path = cache_vector_path(root, key, identity)
            if path.exists():
                try:
                    with np.load(path, allow_pickle=False) as stored:
                        vector = stored['vector']
                        if (str(stored['key']) != key or vector.shape != (320,)
                                or vector.dtype != np.float32 or not np.isfinite(vector).all()
                                or str(stored['sha256']) != sha256(vector.tobytes()).hexdigest()):
                            raise ValueError('Vetor ou identidade inválidos.')
                        vectors[sequence] = vector.copy()
                except (OSError, ValueError, KeyError, EOFError, BadZipFile) as error:
                    raise ValueError(f'Cache ESM-2 inválido: {path}: {error}') from error
            else:
                missing.append((sequence, key, path))
        for start in range(0, len(missing), self.options.batch_size):
            batch = missing[start:start + self.options.batch_size]
            tokens = self._tokens([s for s, _, _ in batch], padded=True)
            if tuple(tokens['input_ids'].shape) != (len(batch), 50):
                raise ValueError('Tokenizer ESM-2 não produziu padding fixo de 50 tokens.')
            tokens = {k: v.to(self.device) for k, v in tokens.items() if k in {'input_ids', 'attention_mask'}}
            with self.torch.inference_mode():
                hidden = self._encoder()(**tokens, output_attentions=False,
                    output_hidden_states=False, return_dict=True).last_hidden_state
                values = masked_mean(hidden, tokens['attention_mask']).cpu().numpy().astype(np.float32)
            if values.shape != (len(batch), 320) or not np.isfinite(values).all():
                raise ValueError('Encoder ESM-2 retornou dimensão/valores inválidos.')
            for (sequence, key, path), vector in zip(batch, values):
                # A unique temporary file plus replace prevents partial/concurrent files.
                with tempfile.NamedTemporaryFile(dir=root, suffix='.tmp', delete=False) as stream:
                    temporary = Path(stream.name)
                    try:
                        np.savez(stream, vector=vector, key=key, sha256=sha256(vector.tobytes()).hexdigest())
                        stream.flush()
                        os.fsync(stream.fileno())
                    except BaseException:
                        stream.close()
                        temporary.unlink(missing_ok=True)
                        raise
                try:
                    os.replace(temporary, path)
                finally:
                    temporary.unlink(missing_ok=True)
                vectors[sequence] = vector
        return np.vstack([vectors[s] for s in sequences])


@lru_cache(maxsize=8)
def _extractor(options_json, contract_json):
    extractor = ESM2Extractor(json.loads(options_json), json.loads(contract_json))
    _instances.append(extractor)
    del _instances[:-8]
    return extractor


_instances = []


def get_extractor(options=None, contract=None):
    # Key reuse by resolved revision, not by a model's training/catalog identity.
    options = asdict(ESM2Options(**(options or {})))
    for existing in _instances:
        if asdict(existing.options) == options and existing._contract == contract and contract is not None:
            return existing
    return _extractor(json.dumps(options, sort_keys=True), json.dumps(contract, sort_keys=True))
