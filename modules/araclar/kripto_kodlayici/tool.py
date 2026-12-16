import hashlib
import base64
import urllib.parse


class Tool:
    """Kripto ve Kodlama Modülü Mantığı"""

    def __init__(self):
        pass

    def generate_hashes(self, text: str = "") -> dict:
        """Verilen metnin MD5, SHA1, SHA256 ve SHA512 hash değerlerini üretir."""
        if not text:
            return {
                "md5": "",
                "sha1": "",
                "sha256": "",
                "sha512": "",
            }

        encoded = text.encode("utf-8")
        return {
            "md5": hashlib.md5(encoded).hexdigest(),
            "sha1": hashlib.sha1(encoded).hexdigest(),
            "sha256": hashlib.sha256(encoded).hexdigest(),
            "sha512": hashlib.sha512(encoded).hexdigest(),
        }

    def base64_encode(self, text: str = "") -> str:
        """Metni Base64 olarak kodlar."""
        if not text:
            return ""
        return base64.b64encode(text.encode("utf-8")).decode("utf-8")

    def base64_decode(self, text: str = "") -> str:
        """Base64 kodlanmış metni çözer."""
        if not text:
            return ""
        try:
            return base64.b64decode(text.encode("utf-8")).decode("utf-8")
        except Exception as e:
            return f"Hata: Geçersiz Base64 verisi ({str(e)})"

    def url_encode(self, text: str = "") -> str:
        """Metni URL Encode formatına çevirir."""
        if not text:
            return ""
        return urllib.parse.quote(text)

    def url_decode(self, text: str = "") -> str:
        """URL Encode formatındaki metni çözer."""
        if not text:
            return ""
        try:
            return urllib.parse.unquote(text)
        except Exception as e:
            return f"Hata: Geçersiz URL verisi ({str(e)})"
