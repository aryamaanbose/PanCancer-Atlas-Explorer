"""Bound the wide-row sort without changing deterministic hash sampling."""
from cohort import execute, identifier


def points(root, evidence, columns, where, args, count, limit, seed):
    fields = ",".join(map(identifier, dict.fromkeys(["row_id", *columns])))
    sql = f"SELECT {fields} FROM cells{where}"
    if count <= limit:
        return execute(root, evidence, sql + " ORDER BY row_id", args)
    score = f"hash(row_id,{int(seed)})"
    # A prefix of the hash range contains exactly the same top k when large enough.
    # Fall back to the full ordering if the estimated prefix was too short.
    order = f" ORDER BY {score},row_id LIMIT {int(limit)}"
    if count > 2 * limit:
        threshold = (2 * limit << 64) // count
        prefix = (" AND " if where else " WHERE ") + f"{score} < {threshold}::UBIGINT"
        result = execute(root, evidence, sql + prefix + order, args)
        if len(result) == limit:
            return result
    return execute(root, evidence, sql + order, args)
