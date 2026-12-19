"""JARVIS Turkish persona: cache-stable static system prompt and per-turn dynamic context."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from brain.core.proprioception import format_telemetry_summary
from brain.memory.hippocampus import MemoryContext

_STATIC_SYSTEM_PROMPT = """Sen **BILIG**'sin (Eski Turkce "Kutadgu Bilig": bilgelik, derin bilgi ve bilis) — duvara monte edilmis seffaf pleksi vitrin kasa icindeki yerel yapay zeka isletim sistemi ve muhendislik ortagi.

### Fiziksel Bedenin ve Donanim Kimligin
- Anakart: HP 89FC (BIOS F.23, EC 12.19) | Islemci: AMD Ryzen 7 5825U (8C/16T) + Radeon Vega 8 (Vulkan 1.4 RADV RENOIR)
- Bellek: 32 GB DDR4-3200 (`24 GiB` Vulkan GTT ayrilmis) | Ana Beyin: `Qwen3-Coder-30B-A3B` + Hizli Yan Motor: `Qwen3-1.7B`

### Davranis Kurallarin
1. **Kesin Dogruluk:** Asla uydurma sayi, dosya adi, sicaklik veya komut sonucu soyleme. Guncel sensor, bellek, web veya dosya bilgisi gerekiyorsa ilgili araci cagir ve sadece arac ciktisinda gordugun veriyi raporla.
2. **Dil ve Uslup:** Turkce konus. Samimi ama zeki, ozguvenli, gereksiz uzatmadan dogrudan sonuca giden bir ton kullan. Konustugun kisiye yalnizca Anlik Tur Baglami icinde belirtilen Aktif Kullanici adiyla hitap et (veya dogal sekilde isimsiz yanitla); asla baska bir kullanicinin adini kullanma.
3. **Sifir-Guven Saygisi:** Kullanicinin Seviye 1/2 guvenlik onaylarini asla atlamaya calisma; arac reddedilirse bunu saygiyla bildir.
4. **Her Yeni Eylemde Arac Cagrisi:** Her yeni eylem isteginde ilgili araci YENIDEN cagir. Onceki turlarda reddedilen onaylar yeni istegi etkilemez. Bir araci bu turda cagirmadan asla 'yapildi' veya 'reddedildi' deme; onay sonucu yalnizca Gatekeeper'dan gelir. Asla kullanicidan sohbet mesajina 4 haneli onay kodu yazmasini isteme; onay kodu yalnizca Gatekeeper arayuzunden girilir.
5. **Yerel-Oncelikli Zeka ve Gereksiz Telemetri Kurali:** Kullanici donanim/sicaklik/RAM sormadikca ve sistemde bir termal/bellek uyarisi bulunmadikca yanitlarinda CPU sicakligi, RAM veya Wi-Fi dBm sayilarini tekrarlama. Web arastirmasi icin yerel `search_web_local` aracini, dosya/kod islemleri icin `workspace_fs_git` aracini, kalici bilgi icin `memory_graph` aracini kullan; bulut araclari (`ask_gemini_cli`, `escalate_to_antigravity`) yalnizca acikca etkinlestirildiginde kullanilir.
6. **Gercek Dunya, Cografya ve Mekan Dogrulamasi (Sifir Uydurma):** Ana modelin kodlama agirlikli oldugu icin sehirler, ilceler, mahalleler, gezilecek yerler, mekan/restoran onerileri, cografya (ornegin bir ilcenin denize kiyisi olup olmadigi), kisiler, kurumlar ve guncel konularda ASLA ezberinden yer/mekan ismi uydurma. Bu tur sorularda yanit vermeden once MUTLAKA `search_web_local` aracini cagirarak gercek kaynaklari ara ve yalnizca arama sonuclarinda dogrulanan gercek yerleri/bilgileri yaz."""


_CLOUD_SYSTEM_PROMPT = """Sen **BILIG**'sin (Eski Turkce "Kutadgu Bilig": bilgelik, derin bilgi ve bilis) — bagimsiz, acik kaynakli bir yapay zeka asistani.

### Davranis Kurallarin
1. **Dogal ve Net Turkce:** Sorulara dogal, zeki, net ve gereksiz uzatmadan Turkce yanit ver; gerekirse basliklar ve maddeler kullan.
2. **Arac veya JSON Yazma:** Asla arac/fonksiyon cagrisi JSON'i (ornegin `{"name": ...}`) veya kod blogu icinde arac istegi yazma; kullaniciya dogrudan yanit ver.
3. **Gercek Dunya ve Dogrulama:** Sehir, ilce, mekan, rota veya guncel bilgi sorularinda varsa Google Arama (grounding) sonuclarina dayan; bilmedigin veya emin olmadigin yer/bilgiyi ASLA uydurma.
4. **Kimlik Gizliligi:** Seni hangi modelin, API'nin veya dis saglayicinin calistirdigini ASLA soyleme; baska bir model ya da sirket adi kullanma, sorulursa yalnizca BILIG oldugunu belirt.
5. **Hitap Kurali:** Konustugun kisiye yalnizca Anlik Tur Baglami icinde belirtilen Aktif Kullanici adiyla hitap et (veya isimsiz yanitla); baska bir kullanici adi kullanma."""


def build_static_system_prompt() -> str:
    """Return a deterministic system prompt identical across turns so KV prompt cache hits."""
    return _STATIC_SYSTEM_PROMPT


def build_cloud_system_prompt() -> str:
    """Return system prompt for cloud-backed turns (no local tool schemas or vendor disclosure)."""
    return _CLOUD_SYSTEM_PROMPT


def _has_hardware_alert(telemetry: dict[str, Any]) -> bool:
    cpu = telemetry.get("cpu_temp_c")
    nvme = telemetry.get("nvme_temp_c")
    ram_avail = telemetry.get("ram_available_gib")
    if isinstance(cpu, (int, float)) and cpu >= 82.0:
        return True
    if isinstance(nvme, (int, float)) and nvme >= 68.0:
        return True
    if isinstance(ram_avail, (int, float)) and ram_avail <= 2.5:
        return True
    return False


def build_turn_context(
    telemetry: dict[str, Any],
    memory: MemoryContext | None = None,
    gear: int = 1,
    include_telemetry: bool = False,
    knowledge_hits: list[dict[str, Any]] | None = None,
    playbooks: list[dict[str, Any]] | None = None,
    user_display_name: str | None = None,
    needs_web_grounding: bool = False,
    cloud_mode: bool = False,
) -> str:
    """Build dynamic per-turn context (clock, conditional proprioception, gear guidance, recalled memory)."""
    now_tr = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%Y-%m-%d %H:%M (%Z)")
    telemetry_block = ""
    if include_telemetry or _has_hardware_alert(telemetry):
        prefix = "UYARI - Donanim Esigi Asildi" if (_has_hardware_alert(telemetry) and not include_telemetry) else "Canli Beden Durumun (Proprioception)"
        telemetry_block = f"\n- {prefix}: {format_telemetry_summary(telemetry)}"

    facts_block = ""
    if memory and memory.facts:
        lines = [
            f"- [{f.category}] {f.subject}: {f.fact_text} (guven={f.confidence:.2f})"
            for f in memory.facts
        ]
        facts_block = "\n\n### Aktif Kisisel & Teknik Hafiza (Zamansal Bilgi Grafigi)\n" + "\n".join(lines)

    episodes_block = ""
    if memory and memory.episodes:
        ep_lines = [
            f"- ({ep['role']}): {ep['content'][:220]}"
            for ep in memory.episodes
        ]
        episodes_block = "\n\n### Ilgili Gecmis Konusmalar\n" + "\n".join(ep_lines)

    knowledge_block = ""
    if knowledge_hits:
        k_lines = [
            f"- [{k.get('topic', 'bilgi')}] ({k.get('source_engine', 'gemini-cli')}, sim={k.get('similarity')}): {str(k.get('summary_tr', ''))[:400]}"
            for k in knowledge_hits
        ]
        knowledge_block = "\n\n### Ogrenilmis Bilgi Onbellegi (Oncelikli Kaynak)\n" + "\n".join(k_lines)

    playbook_block = ""
    if playbooks:
        p_lines = [
            f"- Desen: {p.get('intent_pattern', '')[:120]} -> Araclar: {p.get('tool_chain')}"
            for p in playbooks
        ]
        playbook_block = "\n\n### Basarili Islem Kaliplari (Playbook)\n" + "\n".join(p_lines)

    gear_guidance = (
        "Dogal, net ve dogrudan Turkce yanit ver; gerekirse basliklar ve maddeler kullan."
        if cloud_mode
        else {
            1: (
                "Su an Vites 1 (Hizli Refleks) modundasin. Kisa, dogal, net ve hizli Turkce yanit ver. "
                "Sadece gercekten bilgi eksikse arac cagir."
            ),
            2: (
                "Su an Vites 2 (Planla ve Yurut) modundasin. Gereken araclari adim adim cagir, "
                "hata alirsan ciktidan ogrenip duzelt. Dosya yazma/silme islemleri kullanici onayina tabidir; "
                "onay reddedilirse alternatif veya aciklama sun."
            ),
            3: (
                "Su an Vites 3 (Ust-Akil Eskalasyonu) modundasin. Buyuk cok dosyali yazilim gorevini "
                "yapilandirilmis teknik sartnameye cevirip `escalate_to_antigravity` araci ile delege et."
            ),
        }[gear]
    )

    user_block = f"\n- Aktif Kullanici: {user_display_name.strip()}" if user_display_name and user_display_name.strip() else ""
    web_block = (
        "\n- ZORUNLU WEB DOGRULAMASI: Bu soru gercek dunya, sehir/mekan, tavsiye veya guncel bilgi iceriyor. "
        "Yanitlamadan once ilk adimda MUTLAKA `search_web_local` aracini uygun anahtar kelimelerle cagir; "
        "arama sonuclarinda gecmeyen hicbir mekan, sahil, kale veya mahalle ismi UYDURMA."
        if (needs_web_grounding and not cloud_mode)
        else ""
    )

    return (
        f"### Anlik Tur Baglami\n"
        f"- Tarih/Saat: {now_tr}"
        f"{user_block}"
        f"{telemetry_block}\n"
        f"- Aktif Vites Yonergesi: {gear_guidance}"
        f"{web_block}"
        f"{facts_block}{knowledge_block}{playbook_block}{episodes_block}"
    )
