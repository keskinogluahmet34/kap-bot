"""Bot mesajlarını tablo görseline çevirip gönderir.

Görselin altına kısa bir yazı ve tıklanabilir bağlantı eklenir (grupta aranabilsin diye).
Görsel çizilemez ya da gönderilemezse aynı mesaj eskisi gibi yazıyla gider.
"""

from __future__ import annotations

import html

from common import BASE_DIR, SEND_DELAY, _send, env, extra_destinations, send_telegram

DISCLAIMER = "Yatırım tavsiyesi değildir, bilgilendirme amaçlıdır."
_broken = False      # bu çalışmada çizim bir kez bozulursa sonrakilerde beklemeden yazıya dön


def esc(value) -> str:
    return html.escape(str(value or ""))


def table(head: list[str], rows: list[list[str]], first_bold: bool = True) -> str:
    """Hücreler hazır HTML'dir (esc ile temizlenmiş gelmeli)."""
    h = "".join(f"<th>{esc(x)}" for x in head)
    body = "".join("<tr>" + "".join(
        f"<td{' class=b' if i == 0 and first_bold else ''}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table>{'<tr>' + h + '</tr>' if head else ''}{body}</table>"


def section(title: str) -> str:
    return f"<div class=s>{esc(title)}</div>"


def page(kicker: str, title: str, big: str, right: str, body: str, brand: bool = True, note: str = "") -> str:
    assets = (BASE_DIR / "assets").resolve().as_uri()
    fonts = "".join(f"@font-face{{font-family:Inter;font-weight:{w};src:url({assets}/Inter-{f}.otf)}}"
                    for w, f in ((500, "Medium"), (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold")))
    logo = f'<img src="{assets}/logo.png">' if brand else ""
    foot = f"<div class=f>{'Hacim Bizimle Güzeldir 💫' if brand else ''}<small>{DISCLAIMER}</small></div>"
    return f"""<!doctype html><html lang=tr><meta charset=utf-8><style>{fonts}
*{{box-sizing:border-box}}body{{margin:0;width:1080px;font-family:Inter,sans-serif;font-weight:500;color:#0b111c;background:#fff}}
.p{{padding:36px 52px 34px}}.h{{display:flex;align-items:center;gap:44px}}.h img{{width:320px;mix-blend-mode:lighten}}
.top{{background:#0e151d;color:#fff;margin:-36px -52px 0;padding:32px 52px 32px;border-bottom:4px solid #b8923f}}
.k{{font-size:20px;letter-spacing:3px;font-weight:600}}.l{{width:60px;height:4px;background:#b8923f;margin:14px 0}}
h1{{font-size:46px;line-height:1.15;font-weight:700;margin:0;letter-spacing:-1px}}
.d{{color:#d9ae55;margin-top:20px}}
.d b{{display:block;font-size:50px;line-height:1.05;font-weight:800}}
.d span{{display:block;color:#fff;font-size:26px;font-weight:600;line-height:1.3;margin-top:8px}}
table{{width:100%;border-collapse:collapse;margin-top:22px;font-size:29px}}th{{background:#0b111c;color:#fff;text-align:left;padding:15px 18px;font-size:23px}}
td{{padding:15px 18px;border-bottom:2px solid #e8eaee;line-height:1.35;vertical-align:top;overflow-wrap:anywhere}}.b{{font-weight:700;white-space:nowrap}}
.s{{background:#f5e9d0;font-weight:700;font-size:28px;padding:14px 18px;margin-top:24px}}.s+table{{margin-top:0}}
.up{{color:#17713f;font-weight:700}}.down{{color:#b3261e;font-weight:700}}.big{{font-size:38px;font-weight:800}}
.head{{font-size:42px;line-height:1.3;font-weight:700;margin:30px 0 6px}}.star{{background:#f5e9d0;padding:14px 18px;margin:26px 0 0}}.star i{{font-style:normal;color:#a97f22}}.star+table{{margin-top:0}}
.sub{{font-size:27px;color:#4b5361;margin:12px 0 0}}
.note{{font-size:22px;color:#4b5361;margin:22px 0 0}}.f{{background:#0e151d;color:#d9ae55;text-align:center;font-weight:700;font-size:32px;padding:20px}}.f small{{display:block;color:#c3c8d0;font-size:27px;font-weight:500;margin-top:8px}}</style>
<div class=p><div class=top><div class=h>{logo}<div><div class=k>{esc(kicker)}</div><div class=l></div><h1>{esc(title)}</h1><div class=d><b>{esc(big)}</b><span>{esc(right)}</span></div></div></div></div>
{body}{f'<p class=note>{esc(note)}</p>' if note else ''}</div>{foot}</html>"""


def send_card(page_html: str, caption: str, text: str, thread_id: str = "") -> bool:
    """Görseli ana gruba ve ek gruplara gönderir; text yazılı yedektir."""
    global _broken
    if _broken:
        return send_telegram(text, thread_id)
    import time
    from weekly_fx import render, send_photo
    try:
        png = render(page_html)
    except Exception as exc:
        _broken = True
        print(f"Görsel çizilemedi, yazıyla gönderiliyor: {type(exc).__name__}")
        return send_telegram(text, thread_id)

    def one(chat: str, thread: str) -> bool:
        if send_photo(png, caption, chat, thread):
            time.sleep(SEND_DELAY)
            return True
        return _send(text, chat, thread)

    ok = one(env("CHAT_ID", required=True), thread_id)
    if ok:
        for chat, thread in extra_destinations():
            one(chat, thread)
    return ok
