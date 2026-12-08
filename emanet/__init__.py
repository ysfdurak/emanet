"""Emanet + Usta: çağrı yönlendirme ve kişiye bağımlılık risk haritası."""
import os as _os
import time as _time

__version__ = "1.1.0"

# Saat dilimi (Aralık 2026 portföy taraması): kod yerel saati datetime.now() ile okur (vardiya, gün sınırı, geçiş
# tarihi). Konteyner UTC'dir; TZ verilmezse vardiya 3 saat kayıyordu (08:00-10:59 arası açılan çağrı "gece"
# sayılıyordu). TZ verilmemişse Türkiye saati (UTC+3, 2016'dan beri yaz saati yok) POSIX biçimiyle kurulur:
# zoneinfo dosyası gerektirmez, ince (slim) imajda da çalışır. Kurum başka saat dilimindeyse TZ ortam değişkeni verir.
if not _os.environ.get("TZ"):
    _os.environ["TZ"] = "<+03>-3"
    if hasattr(_time, "tzset"):
        _time.tzset()
