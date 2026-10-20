try:
    import db_sync
except ImportError:
    from backend import db_sync


class FakeCur:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=()):
        self.log.append(("execute", " ".join(sql.split()), params))

    def executemany(self, sql, rows):
        self.log.append(("many", " ".join(sql.split()), list(rows)))


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeConn:
    def __init__(self, old_keys, log):
        self.old_keys = old_keys
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=()):
        self.log.append(("select", " ".join(sql.split()), params))
        rows = self.old_keys
        if "ANY" in sql and params:
            inside = [k for k in rows if k[0].lower() in params[0]]
            rows = [k for k in rows if k not in inside] if "NOT (" in sql else inside
        return FakeResult(rows)

    def cursor(self):
        return FakeCur(self.log)

    def commit(self):
        self.log.append(("commit",))


def _row(brand, n):
    return (brand, f"https://x/{brand}/{n}", {"title": n}, f"{brand}.json", "active", None, None, 0, None)


def _setup(monkeypatch):
    rows = [_row("Khaadi", 1), _row("Khaadi", 2), _row("Gul Ahmed", 1), _row("Gul Ahmed", 2)]
    old = [(r[0], r[1]) for r in rows]
    log = []
    monkeypatch.setattr(db_sync, "_collect", lambda: (rows, [], {"scheduler_state": {"a": 1}}))
    monkeypatch.setattr(db_sync.db, "connect", lambda: FakeConn(old, log))
    return log


def _product_upserts(log):
    return [e for e in log if e[0] == "many" and "INSERT INTO products" in e[1]][0][2]


def test_scoped_by_argument_writes_only_that_brand(monkeypatch):
    monkeypatch.delenv("SYNC_ONLY_BRANDS", raising=False)
    log = _setup(monkeypatch)
    db_sync.sync_to_db(brands=["khaadi"])
    assert {r[0] for r in _product_upserts(log)} == {"Khaadi"}
    deletes = [e for e in log if e[0] == "execute" and e[1].startswith("DELETE")]
    assert deletes and "lower(brand) = ANY" in deletes[0][1]
    assert all(e[2] == [] for e in log if e[0] == "many" and "kv_state" in e[1])


def test_scoped_by_env(monkeypatch):
    monkeypatch.setenv("SYNC_ONLY_BRANDS", "Khaadi")
    log = _setup(monkeypatch)
    db_sync.sync_to_db()
    assert {r[0] for r in _product_upserts(log)} == {"Khaadi"}


def test_unscoped_still_writes_everything(monkeypatch):
    monkeypatch.delenv("SYNC_ONLY_BRANDS", raising=False)
    log = _setup(monkeypatch)
    db_sync.sync_to_db()
    assert {r[0] for r in _product_upserts(log)} == {"Khaadi", "Gul Ahmed"}
    deletes = [e for e in log if e[0] == "execute" and e[1].startswith("DELETE")]
    assert "ANY" not in deletes[0][1]
    assert any(e[0] == "many" and "kv_state" in e[1] for e in log)


def test_skip_brands_leaves_khaadi_alone_but_writes_rest_and_kv(monkeypatch):
    monkeypatch.delenv("SYNC_ONLY_BRANDS", raising=False)
    monkeypatch.setenv("SYNC_SKIP_BRANDS", "Khaadi")
    log = _setup(monkeypatch)
    db_sync.sync_to_db()
    assert {r[0] for r in _product_upserts(log)} == {"Gul Ahmed"}
    deletes = [e for e in log if e[0] == "execute" and e[1].startswith("DELETE")]
    assert "NOT (lower(brand) = ANY" in deletes[0][1]
    kv_rows = [e[2] for e in log if e[0] == "many" and "kv_state" in e[1]]
    assert kv_rows and kv_rows[0] != []
