"""Girişte oturum tablosu taranmaz, oturum tek işlemde yazılır (Kalkan gece yük testi, 19-20 Aralık 2026).

Kalkan'da kurum kipinde p95 600 ms'ye çıktı: her girişte süresi geçmiş oturum silme (DELETE FROM oturum WHERE bitis<?)
dizinsiz tam tarama yapıyordu ve silme + oturum + denetim ayrı yazmalardı (ayrı diske eşitleme). Emanet'in jeton_uret'i
aynı silmeyi dizinsiz yapıyordu (eski kodda kırmızı). Silme ve ekleme zaten tek commit'teydi (sqlite3 örtük işlemi);
test bunu da kilitler: arada commit eklenirse kırmızı olur.
"""
import time

from emanet import db, yetki


def _hazir(tmp_path, monkeypatch):
    monkeypatch.setenv("EMANET_OTURUM_ANAHTARI", "t" * 40)   # anahtar yazması ölçüme karışmasın
    con = db.baglan(tmp_path / "emanet.db")
    simdi = int(time.time())
    con.executemany("INSERT INTO oturum (ozet, kullanici_id, bitis) VALUES (?,?,?)",
                    [(f"eski-{i}", 1, simdi + (3600 if i % 2 else -3600)) for i in range(5000)])
    con.commit()
    return con, simdi


def test_giris_oturum_tablosunu_taramaz_ve_tek_islemde_yazar(tmp_path, monkeypatch):
    con, simdi = _hazir(tmp_path, monkeypatch)
    plan = [r[3] for r in con.execute("EXPLAIN QUERY PLAN DELETE FROM oturum WHERE bitis<?", (simdi,))]
    assert not any(d.startswith("SCAN oturum") for d in plan), plan
    izlenen = []
    con.set_trace_callback(izlenen.append)
    yetki.jeton_uret(con, {"id": 1, "oturum_surumu": 1})
    con.set_trace_callback(None)
    islem = [s.split()[0].upper() for s in izlenen if s.split()[0].upper() in ("BEGIN", "COMMIT")]
    yazma = [s for s in izlenen if s.split()[0].upper() in ("INSERT", "DELETE", "UPDATE")]
    assert len(yazma) == 2 and islem == ["BEGIN", "COMMIT"], izlenen
    assert con.execute("SELECT count(*) FROM oturum WHERE bitis<?", (simdi,)).fetchone()[0] == 0


def test_dizinsiz_eski_veritabaninda_oturum_dizini_kurulur(tmp_path):
    yol = tmp_path / "eski.db"
    con = db.baglan(yol)
    con.execute("DROP INDEX oturum_bitis")   # önceki sürümün dosyası
    con.commit()
    con.close()
    con = db.baglan(yol)
    assert con.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name='oturum_bitis'").fetchone()
