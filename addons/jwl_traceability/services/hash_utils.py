# -*- coding: utf-8 -*-

import hashlib
import json


def compute_canonical_hash(json_string):
    """
    Compute SHA256 hash of canonicalized JSON.
    Uses deterministic JSON serialization (sorted keys).
    """
    try:
        # Parse and re-serialize with sorted keys for canonical form
        data = json.loads(json_string)
        canonical_json = json.dumps(data, sort_keys=True, separators=(',', ':'))
        hash_obj = hashlib.sha256(canonical_json.encode('utf-8'))
        return hash_obj.hexdigest()
    except (json.JSONDecodeError, TypeError) as e:
        raise ValueError(f'Invalid JSON for hashing: {e}')

