"""SQLite yedeği: al, doğrula, geri yükle (ysfdurak.com/sablonlar/kurum-paketi/node/yedek.mjs'in Python karşılığı).

    python -m emanet.yedek al [hedef-klasör]      → emanet-yedek-YYYYMMDD-HHMM.db; uygulama ÇALIŞIRKEN alınabilir
    python -m emanet.yedek dogrula <dosya>         → bütünlük denetimi ve tablo başına satır sayısı
    python -m emanet.yedek geri-yukle <dosya>      → UYGULAMA DURMUŞKEN; mevcut veri önce <db>.eski-<zaman> olarak saklanır
Konteynerde: docker compose exec emanet python -m emanet.yedek al /data/yedek
VACUUM INTO çalışan veritabanının tutarlı kopyasını tek okuma işleminde yazar; geri yüklemede -wal/-shm da kaldırılır.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from .db import DB_YOLU


def _damga() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")


def dogrula(dosya: str | Path) -> dict:
    con = sqlite3.connect(f"file:{dosya}?mode=ro", uri=True)
    try:
        butunluk = con.execute("PRAGMA integrity_check").fetchone()[0]
        adlar = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        tablolar = {a: con.execute(f'SELECT count(*) FROM "{a.replace(chr(34), chr(34) * 2)}"').fetchone()[0] for a in adlar}
        return {"dosya": str(dosya), "bayt": Path(dosya).stat().st_size, "butunluk": butunluk, "tablolar": tablolar}
    finally:
        con.close()


def al(db: str | Path, hedef_klasor: str | Path, sakla: int = 14) -> Path:
    db, hedef_klasor = Path(db), Path(hedef_klasor)
    if not db.exists():
        raise FileNotFoundError(f"Veritabanı bulunamadı: {db}")
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    hedef = hedef_klasor / f"{db.stem}-yedek-{_damga()}.db"
    hedef.unlink(missing_ok=True)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        con.execute("VACUUM INTO ?", (str(hedef),))
    finally:
        con.close()
    if (b := dogrula(hedef)["butunluk"]) != "ok":
        raise RuntimeError(f"Yedek bozuk çıktı ({b}); silinmedi: {hedef}")
    for eski in sorted(hedef_klasor.glob(f"{db.stem}-yedek-*.db"), reverse=True)[sakla:]:
        eski.unlink()
    return hedef


def geri_yukle(yedek: str | Path, db: str | Path) -> Path | None:
    db = Path(db)
    if (b := dogrula(yedek)["butunluk"]) != "ok":
        raise RuntimeError(f"Yedek bozuk ({b}); geri yüklenmedi.")
    onceki = None
    if db.exists():
        onceki = db.with_name(f"{db.name}.eski-{_damga()}")
        db.rename(onceki)
    for ek in ("-wal", "-shm"):
        Path(str(db) + ek).unlink(missing_ok=True)
    shutil.copyfile(yedek, db)
    return onceki


def main(argv: list[str]) -> int:
    komut, arg = (argv + [None, None])[:2]
    db = Path(os.environ.get("YEDEK_DB") or DB_YOLU)
    try:
        if komut == "al":
            print(f"Yedek alındı: {al(db, arg or db.parent / 'yedek', int(os.environ.get('YEDEK_SAKLA', '14')))}")
        elif komut == "dogrula" and arg:
            print(json.dumps(dogrula(arg), ensure_ascii=False, indent=2))
        elif komut == "geri-yukle" and arg:
            onceki = geri_yukle(arg, db)
            print(f"Geri yüklendi: {db}" + (f" (önceki veri: {onceki})" if onceki else "") + ". Uygulamayı başlatın.")
        else:
            print("Kullanım: python -m emanet.yedek al [klasör] | dogrula <dosya> | geri-yukle <dosya>", file=sys.stderr)
            return 2
    except Exception as e:  # noqa: BLE001 — komut satırı aracı: iletiyi yaz, çık
        print(f"Hata: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
