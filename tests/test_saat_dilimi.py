"""Konteyner UTC iken yerel saat Türkiye saati olmalı (vardiya ve gün sınırı). Aralık 2026."""
import os
import subprocess
import sys
import unittest

KOD = ("import emanet, datetime as d, time; from emanet.ogrenme import vardiya_bul; "
       "u = d.datetime.now(d.timezone.utc).replace(tzinfo=None); n = d.datetime.now(); "
       "print(round((n - u).total_seconds() / 3600), vardiya_bul(d.datetime(2026, 12, 8, 9, 0)))")


class SaatDilimi(unittest.TestCase):
    def calistir(self, tz):
        env = {k: v for k, v in os.environ.items() if k != "TZ"}
        if tz is not None:
            env["TZ"] = tz
        return subprocess.run([sys.executable, "-c", KOD], env=env, capture_output=True, text=True, check=True).stdout.split()

    def test_tz_yoksa_turkiye_saati(self):
        fark, vardiya = self.calistir(None)
        self.assertEqual(fark, "3")
        self.assertEqual(vardiya, "gunduz")

    def test_tz_verilirse_o_kullanilir(self):
        fark, _ = self.calistir("UTC")
        self.assertEqual(fark, "0")


if __name__ == "__main__":
    unittest.main()
