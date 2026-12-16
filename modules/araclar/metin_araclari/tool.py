import re
import math


class Tool:
    """Metin Araçları Modülü Mantığı"""

    def __init__(self):
        pass

    def analyze_text(self, text: str = "") -> dict:
        """Metin hakkında detaylı istatistikler üretir."""
        if not text:
            return {
                "characters": 0,
                "characters_no_spaces": 0,
                "words": 0,
                "lines": 0,
                "sentences": 0,
                "paragraphs": 0,
                "reading_time_minutes": 0,
                "reading_time_seconds": 0,
            }

        characters = len(text)
        characters_no_spaces = len(re.sub(r"\s+", "", text))
        words = len(re.findall(r"\b\w+\b", text, re.UNICODE))
        lines = len(text.splitlines()) if text else 0
        
        # Cümle sayımı (. ! ? ile biten veya metin sonu)
        sentences = len([s for s in re.split(r"[.!?]+", text) if s.strip()])
        paragraphs = len([p for p in text.split("\n\n") if p.strip()])

        # Ortalama okuma hızı dakikada 200 kelime kabul edilir
        total_seconds = math.ceil((words / 200) * 60) if words > 0 else 0
        minutes = total_seconds // 60
        seconds = total_seconds % 60

        return {
            "characters": characters,
            "characters_no_spaces": characters_no_spaces,
            "words": words,
            "lines": lines,
            "sentences": max(sentences, 1) if text.strip() else 0,
            "paragraphs": max(paragraphs, 1) if text.strip() else 0,
            "reading_time_minutes": minutes,
            "reading_time_seconds": seconds,
        }

    def _tr_upper(self, text: str) -> str:
        """Türkçe karakter kurallarına uygun büyütme."""
        mapping = {"i": "İ", "ı": "I"}
        for k, v in mapping.items():
            text = text.replace(k, v)
        return text.upper()

    def _tr_lower(self, text: str) -> str:
        """Türkçe karakter kurallarına uygun küçültme."""
        mapping = {"İ": "i", "I": "ı"}
        for k, v in mapping.items():
            text = text.replace(k, v)
        return text.lower()

    def convert_case(self, text: str = "", mode: str = "upper") -> str:
        """Metni belirtilen türe dönüştürür."""
        if not text:
            return ""

        if mode == "upper":
            return self._tr_upper(text)

        elif mode == "lower":
            return self._tr_lower(text)

        elif mode == "title":
            # Kelimelerin baş harflerini büyütme
            words = text.split(" ")
            new_words = []
            for w in words:
                if not w:
                    new_words.append("")
                    continue
                first_char = self._tr_upper(w[0])
                rest = self._tr_lower(w[1:])
                new_words.append(first_char + rest)
            return " ".join(new_words)

        elif mode == "sentence":
            # Cümle başlarını büyütme
            parts = re.split(r"([.!?]\s*)", text)
            result = []
            capitalize_next = True
            for part in parts:
                if not part:
                    continue
                if re.match(r"[.!?]\s*", part):
                    result.append(part)
                    capitalize_next = True
                else:
                    if capitalize_next and part.strip():
                        stripped = part.lstrip()
                        lead_space = part[: len(part) - len(stripped)]
                        first = self._tr_upper(stripped[0])
                        rest = self._tr_lower(stripped[1:])
                        result.append(lead_space + first + rest)
                        capitalize_next = False
                    else:
                        result.append(self._tr_lower(part))
            return "".join(result)

        elif mode == "reverse":
            return text[::-1]

        elif mode == "clean_whitespace":
            # Çoklu boşlukları tek boşluğa indirger ve satır başı/sonu boşlukları temizler
            lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
            # Çoklu boş satırları tek boş satıra indirger
            cleaned = []
            last_was_empty = False
            for line in lines:
                if not line:
                    if not last_was_empty:
                        cleaned.append("")
                        last_was_empty = True
                else:
                    cleaned.append(line)
                    last_was_empty = False
            return "\n".join(cleaned).strip()

        elif mode == "slugify":
            # URL uyumlu slug yapma
            s = self._tr_lower(text)
            tr_map = {
                "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
            }
            for tr, en in tr_map.items():
                s = s.replace(tr, en)
            s = re.sub(r"[^a-z0-9\s-]", "", s)
            s = re.sub(r"[\s_-]+", "-", s).strip("-")
            return s

        return text

    def search_and_replace(self, text: str = "", find_str: str = "", replace_str: str = "", match_case: bool = False) -> str:
        """Bul ve değiştir işlemi gerçekleştirir."""
        if not find_str:
            return text
        if match_case:
            return text.replace(find_str, replace_str)
        else:
            pattern = re.compile(re.escape(find_str), re.IGNORECASE)
            return pattern.sub(replace_str, text)
