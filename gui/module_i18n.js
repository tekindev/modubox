/**
 * ModuBox Modül İçi Çoklu Dil (i18n) Motoru
 * 11 modülün tüm arayüz metinlerini (TR, EN, DE, FR, ES) anlık ve geri döndürülebilir şekilde çevirir.
 */
(function () {
  // [en, de, fr, es]
  const MAP = {
    // Ortak Terimler
    "Temizle": ["Clear", "Leeren", "Effacer", "Limpiar"],
    "Kopyala": ["Copy", "Kopieren", "Copier", "Copiar"],
    "Gözat...": ["Browse...", "Durchsuchen...", "Parcourir...", "Examinar..."],
    "Dosya Seç...": ["Select File...", "Datei wählen...", "Choisir un fichier...", "Elegir archivo..."],
    "Klasör Seç...": ["Select Folder...", "Ordner wählen...", "Choisir un dossier...", "Elegir carpeta..."],
    "Panodan Yapıştır": ["Paste from Clipboard", "Aus Zwischenablage", "Coller du presse-papiers", "Pegar del portapapeles"],
    "Panodan Yapıştır (Ctrl+V)": ["Paste from Clipboard (Ctrl+V)", "Aus Zwischenablage (Strg+V)", "Coller (Ctrl+V)", "Pegar (Ctrl+V)"],
    "Dönüştürmeyi Başlat": ["Start Conversion", "Konvertierung starten", "Démarrer la conversion", "Iniciar conversión"],
    "İptal Et": ["Cancel", "Abbrechen", "Annuler", "Cancelar"],
    "Durdur": ["Stop", "Stopp", "Arrêter", "Detener"],
    "Kapat": ["Close", "Schließen", "Fermer", "Cerrar"],
    "Klasörde Göster": ["Show in Folder", "Im Ordner zeigen", "Afficher dans le dossier", "Mostrar en carpeta"],
    "Klasörü Aç": ["Open Folder", "Ordner öffnen", "Ouvrir le dossier", "Abrir carpeta"],
    "Çıktı Klasörünü Aç": ["Open Output Folder", "Ausgabeordner öffnen", "Ouvrir le dossier de sortie", "Abrir carpeta de salida"],
    "Çıktı Klasörü:": ["Output Folder:", "Ausgabeordner:", "Dossier de sortie :", "Carpeta de salida:"],
    "Çıktı klasörü...": ["Output folder...", "Ausgabeordner...", "Dossier de sortie...", "Carpeta de salida..."],
    "Listeyi Temizle": ["Clear List", "Liste leeren", "Vider la liste", "Limpiar lista"],
    "Tüm listeyi temizle": ["Clear entire list", "Gesamte Liste leeren", "Tout effacer", "Limpiar toda la lista"],
    "0 dosya seçildi": ["0 files selected", "0 Dateien ausgewählt", "0 fichier sélectionné", "0 archivos seleccionados"],
    "Dosya Adı": ["File Name", "Dateiname", "Nom du fichier", "Nombre de archivo"],
    "Boyut": ["Size", "Größe", "Taille", "Tamaño"],
    "Durum": ["Status", "Status", "État", "Estado"],
    "Format": ["Format", "Format", "Format", "Formato"],
    "Format:": ["Format:", "Format:", "Format :", "Formato:"],
    "Kısayollar": ["Shortcuts", "Tastenkürzel", "Raccourcis", "Atajos"],
    "Kısayol": ["Shortcut", "Kürzel", "Raccourci", "Atajo"],
    "Yapıştır": ["Paste", "Einfügen", "Coller", "Pegar"],

    // Belge Dönüştürücü
    "Belge Dönüştürme": ["Document Converter", "Dokumentkonverter", "Convertisseur de documents", "Conversor de documentos"],
    "Belgeleri (DOCX, PDF, EPUB, TXT, HTML vb.) ve resimleri dönüştürme, tek belgede birleştirme": [
      "Convert documents (DOCX, PDF, EPUB, TXT, HTML, etc.) and images or merge into one document",
      "Dokumente (DOCX, PDF, EPUB, TXT, HTML) und Bilder konvertieren oder zusammenführen",
      "Convertir des documents (DOCX, PDF, EPUB, TXT, HTML) et images ou fusionner",
      "Convierte documentos (DOCX, PDF, EPUB, TXT, HTML) e imágenes o combínalos"
    ],
    "1. Belge ve Resimleri Seç": ["1. Select Documents & Images", "1. Dokumente & Bilder wählen", "1. Choisir documents et images", "1. Elegir documentos e imágenes"],
    "2. Hedef Belge Formatı": ["2. Target Document Format", "2. Zielformat", "2. Format cible", "2. Formato de destino"],
    "3. Birleştirme ve Çıktı Yapılandırması": ["3. Merge & Output Settings", "3. Zusammenführen & Ausgabe", "3. Fusion et sortie", "3. Fusión y salida"],
    "Belge / Resim Seç...": ["Select Document / Image...", "Dokument / Bild wählen...", "Choisir document / image...", "Elegir documento / imagen..."],
    "Klasör Seç (Otomatik Tek Belge)": ["Select Folder (Auto Merge)", "Ordner wählen (Auto-Fusion)", "Dossier (fusion auto)", "Carpeta (fusión auto)"],
    "Belgeleri ve görselleri buraya sürükleyip bırakın veya panodan yapıştırın": [
      "Drag and drop documents & images here or paste from clipboard",
      "Dokumente und Bilder hierher ziehen oder aus Zwischenablage einfügen",
      "Glissez-déposez des documents et images ici ou collez-les",
      "Arrastra y suelta documentos e imágenes aquí o pega del portapapeles"
    ],
    "Dönüştürülecek Formatı Seçin:": ["Select Target Format:", "Zielformat wählen:", "Choisir le format :", "Elige el formato:"],
    "Tüm belgeleri ve resimleri TEK BİR BELGEDE birleştir": [
      "Merge all documents and images into ONE DOCUMENT",
      "Alle Dokumente und Bilder in EIN DOKUMENT zusammenführen",
      "Fusionner tous les fichiers en UN SEUL DOCUMENT",
      "Combinar todos los archivos en UN SOLO DOCUMENTO"
    ],
    "Birleştirilmiş Belge Adı:": ["Merged Document Name:", "Name des Gesamtdokuments:", "Nom du document fusionné :", "Nombre del documento unido:"],
    "Bölüm başlığı olarak dosya adını ekle": ["Add file name as section heading", "Dateiname als Überschrift einfügen", "Ajouter le nom comme titre", "Añadir nombre como título"],
    "Dosyalar arasına sayfa sonu (Page Break) ekle": ["Insert page break between files", "Seitenumbruch zwischen Dateien", "Saut de page entre fichiers", "Salto de página entre archivos"],
    "Ön Ad (Prefix):": ["Prefix:", "Präfix:", "Préfixe :", "Prefijo:"],
    "Son Ad (Suffix):": ["Suffix:", "Suffix:", "Suffixe :", "Sufijo:"],

    // EXIF Görüntüleyici
    "EXIF & Fotoğraf Analizcisi": ["EXIF & Photo Analyzer", "EXIF- & Foto-Analyser", "Analyseur EXIF & Photo", "Analizador EXIF y Fotos"],
    "Kapsamlı kamera, lens, pozlama parametreleri, GPS harita konumu ve PDF raporu oluşturma": [
      "Inspect camera, lens, exposure settings, GPS location, and export PDF reports",
      "Kamera-, Objektiv-, Belichtungsdaten, GPS-Position und PDF-Berichte prüfen",
      "Inspectez appareil, objectif, exposition, GPS et générez un rapport PDF",
      "Inspecciona cámara, lente, exposición, ubicación GPS y genera informes PDF"
    ],
    "Fotoğraf Yükleyin veya Sürükleyin": ["Upload or Drag a Photo", "Foto hochladen oder ziehen", "Téléverser ou glisser une photo", "Sube o arrastra una foto"],
    "Fotoğraf Seç...": ["Select Photo...", "Foto wählen...", "Choisir une photo...", "Elegir foto..."],
    "GPS Coğrafi Konum Bulundu": ["GPS Location Found", "GPS-Standort gefunden", "Position GPS trouvée", "Ubicación GPS encontrada"],
    "Kamera & Lens": ["Camera & Lens", "Kamera & Objektiv", "Appareil & Objectif", "Cámara y Lente"],
    "Pozlama & Çekim": ["Exposure & Shooting", "Belichtung & Aufnahme", "Exposition & Prise", "Exposición y Disparo"],
    "Dosya & Görsel": ["File & Image", "Datei & Bild", "Fichier & Image", "Archivo e Imagen"],
    "Tarih & Zaman": ["Date & Time", "Datum & Zeit", "Date & Heure", "Fecha y Hora"],
    "Etiket adı, ID veya değer ara (örn: ISO, GPS, FNumber, Lens)...": [
      "Search tag name, ID or value (e.g. ISO, GPS, Lens)...",
      "Tag-Name, ID oder Wert suchen (z.B. ISO, GPS, Lens)...",
      "Rechercher un tag, ID ou valeur (ex: ISO, GPS)...",
      "Buscar etiqueta, ID o valor (ej: ISO, GPS)..."
    ],

    // Kripto & Kodlama
    "Kripto & Kodlama": ["Crypto & Encoding", "Krypto & Kodierung", "Crypto & Encodage", "Cripto y Codificación"],
    "Kriptografik özetler (Hash), Base64 ve URL kodlama / çözme araçları": [
      "Cryptographic hashes, Base64 and URL encode / decode utilities",
      "Kryptografische Hashes, Base64- und URL-Kodierung/-Dekodierung",
      "Hachages cryptographiques, encodage/décodage Base64 et URL",
      "Resúmenes criptográficos (Hash), Base64 y codificación/decodificación URL"
    ],
    "İşlenecek Metin / Veri": ["Input Text / Data", "Eingabetext / Daten", "Texte / Données d'entrée", "Texto / Datos de entrada"],
    "Hash hesaplamak veya kodlamak istediğiniz metni buraya yazın...": [
      "Type or paste text to hash or encode here...",
      "Text zum Hashen oder Kodieren hier eingeben...",
      "Saisissez le texte à hacher ou encoder ici...",
      "Escribe aquí el texto para calcular hash o codificar..."
    ],
    "Kriptografik Hash Değerleri": ["Cryptographic Hash Values", "Kryptografische Hash-Werte", "Valeurs de hachage", "Valores Hash criptográficos"],
    "Kodlama ve Çözme (Encode / Decode)": ["Encode / Decode", "Kodieren / Dekodieren", "Encoder / Décoder", "Codificar / Decodificar"],
    "Kodla (Encode)": ["Encode", "Kodieren", "Encoder", "Codificar"],
    "Çöz (Decode)": ["Decode", "Dekodieren", "Décoder", "Decodificar"],
    "URL Kodlama": ["URL Encoding", "URL-Kodierung", "Encodage URL", "Codificación URL"],
    "Sonucu Kopyala": ["Copy Result", "Ergebnis kopieren", "Copier le résultat", "Copiar resultado"],

    // Medya Dönüştürücü
    "Medya Dönüştürücü": ["Media Converter", "Medienkonverter", "Convertisseur média", "Conversor multimedia"],
    "1. Medya Dosyaları veya Klasör Seçimi": ["1. Select Media Files or Folder", "1. Mediendateien oder Ordner wählen", "1. Choisir fichiers média ou dossier", "1. Elegir archivos o carpeta"],
    "2. Hedef Format ve Çıktı Ayarları": ["2. Target Format & Output Settings", "2. Zielformat & Ausgabe", "2. Format cible et sortie", "2. Formato y salida"],
    "3. Dönüştürme Kontrolü": ["3. Conversion Control", "3. Konvertierungssteuerung", "3. Contrôle de conversion", "3. Control de conversión"],
    "Dosyaları buraya sürükleyin veya panodan yapıştırın": [
      "Drag media files here or paste from clipboard",
      "Mediendateien hierher ziehen oder aus Zwischenablage einfügen",
      "Glissez les fichiers ici ou collez du presse-papiers",
      "Arrastra archivos aquí o pega del portapapeles"
    ],
    "Klasör Yükle": ["Load Folder", "Ordner laden", "Charger un dossier", "Cargar carpeta"],
    "Kuyruktaki Dosyalar": ["Queued Files", "Warteschlange", "Fichiers en file", "Archivos en cola"],
    "Genel İlerleme": ["Overall Progress", "Gesamtfortschritt", "Progression globale", "Progreso general"],
    "Canlı İşlem Kayıtları (Logları Göster)": ["Live Logs (Show Logs)", "Live-Protokolle anzeigen", "Journaux en direct", "Registros en vivo"],

    // Metin Araçları
    "Metin Araçları": ["Text Tools", "Textwerkzeuge", "Outils texte", "Herramientas de texto"],
    "Kelime sayacı, büyük/küçük harf dönüşümleri ve metin düzenleme araçları": [
      "Word counter, case conversions, and text manipulation utilities",
      "Wortzähler, Groß-/Kleinschreibung und Textbearbeitung",
      "Compteur de mots, casse et édition de texte",
      "Contador de palabras, mayúsculas/minúsculas y edición de texto"
    ],
    "Girdi Metni": ["Input Text", "Eingabetext", "Texte d'entrée", "Texto de entrada"],
    "Analiz etmek veya dönüştürmek istediğiniz metni buraya yazın veya yapıştırın...": [
      "Type or paste text to analyze or transform here...",
      "Text zum Analysieren oder Umwandeln hier eingeben...",
      "Saisissez ou collez le texte à analyser ici...",
      "Escribe o pega el texto para analizar o convertir aquí..."
    ],
    "Karakter": ["Characters", "Zeichen", "Caractères", "Caracteres"],
    "Boşluksuz": ["No Spaces", "Ohne Leerz.", "Sans espaces", "Sin espacios"],
    "Kelime": ["Words", "Wörter", "Mots", "Palabras"],
    "Satır": ["Lines", "Zeilen", "Lignes", "Líneas"],
    "Cümle": ["Sentences", "Sätze", "Phrases", "Oraciones"],
    "Okuma Süresi": ["Reading Time", "Lesezeit", "Temps de lecture", "Tiempo de lectura"],
    "Dönüştürme İşlemleri": ["Text Transformations", "Textumwandlungen", "Transformations", "Transformaciones"],
    "BÜYÜK HARF": ["UPPERCASE", "GROSSBUCHSTABEN", "MAJUSCULES", "MAYÚSCULAS"],
    "küçük harf": ["lowercase", "kleinbuchstaben", "minuscules", "minúsculas"],
    "Başlık Düzeni": ["Title Case", "Titelformat", "Première Lettre Maj.", "Formato Título"],
    "Cümle düzeni": ["Sentence case", "Satzanfang groß", "Casse de phrase", "Tipo oración"],
    "Ters Çevir": ["Reverse", "Umkehren", "Inverser", "Invertir"],
    "Boşlukları Temizle": ["Clean Whitespace", "Leerzeichen bereinigen", "Nettoyer espaces", "Limpiar espacios"],
    "Bul ve Değiştir": ["Find & Replace", "Suchen & Ersetzen", "Rechercher & Remplacer", "Buscar y reemplazar"],
    "Aranacak Kelime / İfade": ["Find Text", "Suchbegriff", "Texte à rechercher", "Texto a buscar"],
    "Yeni Değer": ["Replace With", "Ersetzen durch", "Remplacer par", "Reemplazar con"],
    "Büyük/Küçük Harfe Duyarlı": ["Case Sensitive", "Groß-/Kleinschreibung beachten", "Sensible à la casse", "Distinguir mayúsculas"],
    "Tümünü Değiştir": ["Replace All", "Alle ersetzen", "Tout remplacer", "Reemplazar todo"],
    "Metni Temizle": ["Clear Text", "Text leeren", "Effacer le texte", "Limpiar texto"],
    "Panoya Kopyala": ["Copy to Clipboard", "In Zwischenablage kopieren", "Copier dans le presse-papiers", "Copiar al portapapeles"],

    // QR Kod Oluşturucu
    "QR Kod Oluşturucu": ["QR Code Generator", "QR-Code-Generator", "Générateur de QR Code", "Generador de códigos QR"],
    "Canlı oluşturma, 30+ özel şekil seçimi, renk stilleri ve yüksek çözünürlüklü indirme": [
      "Live preview, 30+ custom shapes, color presets, and high-res PNG/SVG export",
      "Live-Vorschau, über 30 Formen, Farbpaletten und PNG/SVG-Export",
      "Aperçu en direct, 30+ formes, couleurs et export PNG/SVG haute résolution",
      "Vista previa en vivo, más de 30 formas, colores y exportación PNG/SVG"
    ],
    "Düz Metin": ["Plain Text", "Klartext", "Texte brut", "Texto plano"],
    "Web Sitesi URL": ["Website URL", "Website-URL", "URL du site", "URL del sitio"],
    "Wi-Fi Ağı": ["Wi-Fi Network", "WLAN-Netzwerk", "Réseau Wi-Fi", "Red Wi-Fi"],
    "Kişi (vCard)": ["Contact (vCard)", "Kontakt (vCard)", "Contact (vCard)", "Contacto (vCard)"],
    "E-posta": ["Email", "E-Mail", "E-mail", "Correo"],
    "QR Kod İçeriği": ["QR Code Content", "QR-Code-Inhalt", "Contenu du QR Code", "Contenido del código QR"],
    "QR koda dönüştürmek istediğiniz metin veya bağlantıyı buraya yazın...": [
      "Type text or URL to encode as a QR code...",
      "Text oder URL für den QR-Code eingeben...",
      "Saisissez le texte ou lien pour le QR code...",
      "Escribe el texto o enlace para generar el QR..."
    ],
    "Ağ Adı (SSID)": ["Network Name (SSID)", "Netzwerkname (SSID)", "Nom du réseau (SSID)", "Nombre de red (SSID)"],
    "Şifre": ["Password", "Passwort", "Mot de passe", "Contraseña"],
    "Güvenlik Türü": ["Security Type", "Sicherheitstyp", "Type de sécurité", "Tipo de seguridad"],
    "Renk Paleti": ["Color Palette", "Farbpalette", "Palette de couleurs", "Paleta de colores"],

    // QR Kod Tarayıcı
    "QR Kod Tarayıcı": ["QR Code Scanner", "QR-Code-Scanner", "Scanner de QR Code", "Escáner de códigos QR"],
    "Dosya yükleme, panodan görsel alma ve canlı kamera ile anında QR kod okuma": [
      "Scan QR codes from image files, clipboard, or live webcam",
      "QR-Codes aus Bilddateien, Zwischenablage oder Live-Kamera lesen",
      "Scannez des QR codes depuis un fichier, presse-papiers ou caméra",
      "Escanea códigos QR desde archivos, portapapeles o cámara en vivo"
    ],
    "Dosya Yükle": ["Upload File", "Datei hochladen", "Charger un fichier", "Subir archivo"],
    "Görseli buraya sürükleyin veya seçin (PNG, JPG, WEBP)": [
      "Drag an image here or select (PNG, JPG, WEBP)",
      "Bild hierher ziehen oder wählen (PNG, JPG, WEBP)",
      "Glissez une image ici ou choisissez (PNG, JPG, WEBP)",
      "Arrastra una imagen aquí o elige (PNG, JPG, WEBP)"
    ],
    "Panodaki İçeriği Al": ["Scan from Clipboard", "Aus Zwischenablage", "Depuis le presse-papiers", "Desde el portapapeles"],
    "Kopyalanmış ekran görüntüsü, resim veya dosyayı doğrudan tara": [
      "Scan a copied screenshot, image, or file directly",
      "Kopierten Screenshot, Bild oder Datei direkt scannen",
      "Scanner directement une capture ou image copiée",
      "Escanea una captura o imagen copiada directamente"
    ],
    "Kamera ile Tara": ["Scan with Camera", "Mit Kamera scannen", "Scanner avec la caméra", "Escanear con cámara"],
    "Webcam veya yerel kamera penceresi ile canlı QR yakalama": [
      "Live QR capture using webcam or native camera window",
      "Live-QR-Erfassung per Webcam oder nativem Kamerafenster",
      "Capture QR en direct via webcam ou caméra native",
      "Captura QR en vivo mediante webcam o cámara nativa"
    ],
    "QR kodu merkezdeki kareye hizalayın, otomatik algılanacaktır.": [
      "Align the QR code inside the center frame; it will be detected automatically.",
      "QR-Code im mittleren Rahmen ausrichten; er wird automatisch erkannt.",
      "Alignez le QR code au centre ; il sera détecté automatiquement.",
      "Alinea el código QR en el cuadro central; se detectará automáticamente."
    ],
    "Tarama sonucu burada görüntülenecektir...": [
      "Scan result will appear here...",
      "Scan-Ergebnis wird hier angezeigt...",
      "Le résultat du scan apparaîtra ici...",
      "El resultado del escaneo aparecerá aquí..."
    ],
    "Metni Kopyala": ["Copy Text", "Text kopieren", "Copier le texte", "Copiar texto"],
    "Web Bağlantısını Aç": ["Open Web Link", "Weblink öffnen", "Ouvrir le lien", "Abrir enlace web"],

    // Resim Dönüştürücü
    "Resim Dönüştürücü": ["Image Converter", "Bildkonverter", "Convertisseur d'images", "Conversor de imágenes"],
    "Görselleri WEBP, PNG, JPG, ICO, PDF ve diğer formatlara dönüştürme, boyutlandırma ve sıkıştırma": [
      "Convert, resize, and compress images to WEBP, PNG, JPG, ICO, PDF, and more",
      "Bilder in WEBP, PNG, JPG, ICO, PDF konvertieren, skalieren und komprimieren",
      "Convertir, redimensionner et compresser en WEBP, PNG, JPG, ICO, PDF",
      "Convierte, redimensiona y comprime imágenes a WEBP, PNG, JPG, ICO, PDF"
    ],
    "1. Görselleri Seç veya Yapıştır": ["1. Select or Paste Images", "1. Bilder wählen oder einfügen", "1. Choisir ou coller des images", "1. Elegir o pegar imágenes"],
    "2. Hedef Format Seçimi": ["2. Target Format", "2. Zielformat", "2. Format cible", "2. Formato de destino"],
    "3. Görsel İşleme ve Optimizasyon Ayarları": ["3. Processing & Optimization", "3. Bearbeitung & Optimierung", "3. Traitement et optimisation", "3. Procesamiento y optimización"],
    "0 görsel seçildi": ["0 images selected", "0 Bilder ausgewählt", "0 image sélectionnée", "0 imágenes seleccionadas"],
    "Görselleri buraya sürükleyip bırakın veya panodan yapıştırın": [
      "Drag and drop images here or paste from clipboard",
      "Bilder hierher ziehen oder aus Zwischenablage einfügen",
      "Glissez-déposez des images ici ou collez-les",
      "Arrastra y suelta imágenes aquí o pega del portapapeles"
    ],
    "Kalite & Sıkıştırma": ["Quality & Compression", "Qualität & Komprimierung", "Qualité et compression", "Calidad y compresión"],
    "Döndürme & Yönlendirme": ["Rotation & Orientation", "Drehung & Ausrichtung", "Rotation et orientation", "Rotación y orientación"],
    "Renk Modu & Arka Plan": ["Color Mode & Background", "Farbmodus & Hintergrund", "Mode couleur et fond", "Modo de color y fondo"],

    // Ses Düzenleyici
    "Ses Düzenleme Aracı": ["Audio Editor", "Audio-Editor", "Éditeur audio", "Editor de audio"],
    "Ses Dosyası Ekle": ["Add Audio File", "Audiodatei hinzufügen", "Ajouter un fichier audio", "Añadir archivo de audio"],
    "Panodan Ekle": ["Paste Audio", "Audio einfügen", "Coller l'audio", "Pegar audio"],
    "Ses Akışı Sıralaması (Timeline)": ["Audio Timeline", "Audio-Zeitleiste", "Chronologie audio", "Línea de tiempo"],
    "0 parça": ["0 tracks", "0 Spuren", "0 piste", "0 pistas"],
    "Henüz ses kaydı eklenmedi": ["No audio track added yet", "Noch keine Audiospur hinzugefügt", "Aucune piste audio ajoutée", "Aún no hay pistas de audio"],
    "Seçilen Kısmı Dinle": ["Play Selection", "Auswahl abspielen", "Lire la sélection", "Reproducir selección"],
    "Seçili Kısmı Sil": ["Delete Selection", "Auswahl löschen", "Supprimer la sélection", "Eliminar selección"],
    "Seçili Kısmı Ayrı Parça Yap": ["Split Selection to Track", "Auswahl als Spur", "Extraire comme piste", "Separar selección"],
    "Seçili Parçayı Dinle": ["Play Selected Track", "Spur abspielen", "Lire la piste", "Reproducir pista"],
    "Seçili Parçayı İndir": ["Export Selected Track", "Spur exportieren", "Exporter la piste", "Exportar pista"],

    // Ses Kaydedici
    "Ses Kaydedici & Seslendirme": ["Audio Recorder & Voiceover", "Audiorekorder & Sprachaufnahme", "Enregistreur audio & Voix off", "Grabadora de audio"],
    "Erişilebilir tekil ses kaydı ve metin-ses eşleştirmeli klasör stüdyosu": [
      "Accessible single audio recorder and script-synced take studio",
      "Barrierefreier Audiorekorder mit Skript-Synchronisation",
      "Enregistreur audio accessible avec studio de prises synchronisées",
      "Grabadora de audio accesible y estudio de tomas con guion"
    ],
    "Normal Kayıt": ["Standard Recording", "Standardaufnahme", "Enregistrement standard", "Grabación normal"],
    "Klasör Kaydı (Seslendirmen Modu)": ["Folder Mode (Voiceover)", "Ordnermodus (Sprecher)", "Mode dossier (Voix off)", "Modo carpeta (Locución)"],
    "Mikrofon:": ["Microphone:", "Mikrofon:", "Microphone :", "Micrófono:"],
    "Mikrofonları Yenile": ["Refresh Microphones", "Mikrofone aktualisieren", "Actualiser les micros", "Actualizar micrófonos"],
    "Kaydı Başlat (Boşluk Tuşu)": ["Start Recording (Space)", "Aufnahme starten (Leertaste)", "Démarrer (Espace)", "Iniciar grabación (Espacio)"],
    "Duraklat": ["Pause", "Pause", "Pause", "Pausar"],
    "Kaydı Bitir": ["Finish Recording", "Aufnahme beenden", "Terminer", "Finalizar"],
    "Kayıt Almaya Hazır": ["Ready to Record", "Aufnahmebereit", "Prêt à enregistrer", "Listo para grabar"],
    "Bilgisayara Kaydet (.mp3)": ["Save to PC (.mp3)", "Auf PC speichern (.mp3)", "Enregistrer (.mp3)", "Guardar en PC (.mp3)"],
    "Metninizi buraya yapıştırın...": ["Paste your script here...", "Skript hier einfügen...", "Collez votre texte ici...", "Pega tu guion aquí..."],
    "Metni Otomatik Böl": ["Auto-Split Script", "Text automatisch teilen", "Diviser automatiquement", "Dividir texto auto"],

    // YouTube İndirici
    "YouTube İndirici": ["YouTube Downloader", "YouTube-Downloader", "Téléchargeur YouTube", "Descargador de YouTube"],
    "Tekil video veya oynatma listesi indirme, önizleme, MP3/MP4 format ve kalite seçenekleri": [
      "Download single videos or playlists with preview, MP3/MP4 format and quality options",
      "Einzelvideos oder Playlists mit Vorschau, MP3/MP4-Format und Qualität laden",
      "Téléchargez vidéos et playlists avec aperçu, MP3/MP4 et choix de qualité",
      "Descarga vídeos o listas con vista previa, formato MP3/MP4 y calidad"
    ],
    "Bilgileri Getir": ["Fetch Info", "Infos abrufen", "Récupérer les infos", "Obtener info"],
    "Bağlantıyı Temizle": ["Clear Link", "Link leeren", "Effacer le lien", "Limpiar enlace"],
    "Kalite / Çözünürlük": ["Quality / Resolution", "Qualität / Auflösung", "Qualité / Résolution", "Calidad / Resolución"],
    "Kayıt Klasörü": ["Save Folder", "Zielordner", "Dossier d'enregistrement", "Carpeta de descarga"],
    "Seçili Videoları İndir": ["Download Selected", "Ausgewählte laden", "Télécharger la sélection", "Descargar seleccionados"],
    "0 video indirilmek üzere hazır": ["0 videos ready to download", "0 Videos bereit", "0 vidéo prête", "0 vídeos listos"],
    "Video Önizleme": ["Video Preview", "Videovorschau", "Aperçu vidéo", "Vista previa"],

    // QR Dosya Aktarımı
    "QR Dosya Aktarımı": ["QR File Transfer", "QR-Dateiübertragung", "Transfert QR", "Transferencia QR"],
    "QR kod okutarak telefon ve bilgisayar arasında aynı Wi-Fi üzerinden çift yönlü dosya ve metin aktarımı": [
      "Two-way wireless file and text transfer between phone and PC over local Wi-Fi via QR code",
      "Bidirektionale Datei- und Textübertragung zwischen Handy und PC per QR-Code im WLAN",
      "Transfert bidirectionnel de fichiers et textes entre téléphone et PC en Wi-Fi par QR code",
      "Transferencia bidireccional de archivos y texto entre teléfono y PC por Wi-Fi mediante código QR"
    ],
    "Sunucuyu Başlat": ["Start Server", "Server starten", "Démarrer le serveur", "Iniciar servidor"],
    "Sunucuyu Durdur": ["Stop Server", "Server stoppen", "Arrêter le serveur", "Detener servidor"],
    "Durdu": ["Stopped", "Gestoppt", "Arrêté", "Detenido"],
    "Yeni QR": ["New QR", "Neuer QR", "Nouveau QR", "Nuevo QR"],
    "Aktarım Sunucusu Hazır": ["Transfer Server Ready", "Übertragungsserver bereit", "Serveur prêt", "Servidor listo"],
    "Telefonunuzla eşleştirmek için sunucuyu başlatın ve ekrandaki QR kodu okutun.": [
      "Start the server and scan the QR code with your phone to pair.",
      "Starten Sie den Server und scannen Sie den QR-Code mit Ihrem Handy.",
      "Démarrez le serveur et scannez le QR code avec votre téléphone.",
      "Inicia el servidor y escanea el código QR con tu teléfono."
    ],
    "Yerel Ağ Adresi (IP)": ["Local Network Address (IP)", "Lokale Netzwerkadresse (IP)", "Adresse réseau locale (IP)", "Dirección de red local (IP)"],
    "Bağlantı İpuçları": ["Connection Tips", "Verbindungstipps", "Conseils de connexion", "Consejos de conexión"],
    "Telefondan Gelenler": ["From Phone", "Vom Handy", "Depuis le téléphone", "Desde el teléfono"],
    "Telefona Gönder": ["Send to Phone", "Ans Handy senden", "Envoyer au téléphone", "Enviar al teléfono"],
    "Gelen Dosyalar": ["Received Files", "Empfangene Dateien", "Fichiers reçus", "Archivos recibidos"],
    "Gelen Metin ve Linkler": ["Received Text & Links", "Empfangene Texte & Links", "Textes et liens reçus", "Textos y enlaces recibidos"],
    "Telefondan henüz dosya gelmedi.": ["No files received from phone yet.", "Noch keine Dateien vom Handy erhalten.", "Aucun fichier reçu du téléphone.", "Aún no se han recibido archivos."],
    "Telefondan henüz metin gelmedi.": ["No text received from phone yet.", "Noch kein Text vom Handy erhalten.", "Aucun texte reçu du téléphone.", "Aún no se ha recibido texto."],
    "Telefona Dosya Paylaş": ["Share Files to Phone", "Dateien ans Handy teilen", "Partager des fichiers", "Compartir archivos al teléfono"],
    "Telefona paylaşılan dosya yok.": ["No files shared to phone.", "Keine Dateien geteilt.", "Aucun fichier partagé.", "No hay archivos compartidos."],
    "Telefona Metin / Link Gönder": ["Send Text / Link to Phone", "Text / Link ans Handy senden", "Envoyer texte / lien", "Enviar texto / enlace"],
    "Telefona göndermek istediğiniz metin veya bağlantıyı yazın...": [
      "Type text or link to send to your phone...",
      "Text oder Link zum Senden ans Handy eingeben...",
      "Saisissez un texte ou un lien à envoyer au téléphone...",
      "Escribe texto o enlace para enviar al teléfono..."
    ],
    "Telefona gönderilen metin yok.": ["No text sent to phone.", "Kein Text gesendet.", "Aucun texte envoyé.", "No se ha enviado texto."],
    "Tarayıcıda Aç": ["Open in Browser", "Im Browser öffnen", "Ouvrir dans le navigateur", "Abrir en navegador"],
    "Kaldır": ["Remove", "Entfernen", "Retirer", "Quitar"],
    "Aç": ["Open", "Öffnen", "Ouvrir", "Abrir"],
  };

  const LANG_INDEX = { en: 0, de: 1, fr: 2, es: 3 };

  function translateText(trText, lang) {
    if (!trText || lang === "tr") return trText;
    const idx = LANG_INDEX[lang];
    if (idx === undefined) return trText;
    const entry = MAP[trText];
    return entry ? entry[idx] : trText;
  }

  function translateModuleContainer(lang) {
    const container = document.getElementById("module-container");
    if (!container) return;
    const activeLang = lang || (window.I18N ? window.I18N.getLanguage() : "tr");

    // 1. Metin düğümlerini çevir (ikon SVG'lerini bozmadan)
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.parentElement) return NodeFilter.FILTER_REJECT;
        const tag = node.parentElement.tagName;
        if (tag === "SCRIPT" || tag === "STYLE" || tag === "SVG" || tag === "PATH") {
          return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      },
    });

    let node;
    while ((node = walker.nextNode())) {
      const raw = node.nodeValue;
      if (!raw || !raw.trim()) continue;
      if (node._i18nOrig === undefined) {
        const trimmed = raw.replace(/\s+/g, " ").trim();
        if (MAP[trimmed]) {
          node._i18nOrig = trimmed;
          node._i18nLead = raw.match(/^\s*/)[0];
          node._i18nTrail = raw.match(/\s*$/)[0];
        }
      }
      if (node._i18nOrig) {
        const translated = translateText(node._i18nOrig, activeLang);
        node.nodeValue = node._i18nLead + translated + node._i18nTrail;
      }
    }

    // 2. placeholder ve title özniteliklerini çevir
    container.querySelectorAll("[placeholder], [data-i18n-orig-ph]").forEach((el) => {
      if (!el.dataset.i18nOrigPh) {
        const ph = (el.getAttribute("placeholder") || "").trim();
        if (MAP[ph]) el.dataset.i18nOrigPh = ph;
      }
      if (el.dataset.i18nOrigPh) {
        el.setAttribute("placeholder", translateText(el.dataset.i18nOrigPh, activeLang));
      }
    });

    container.querySelectorAll("[title], [data-i18n-orig-title]").forEach((el) => {
      if (!el.dataset.i18nOrigTitle) {
        const ttl = (el.getAttribute("title") || "").trim();
        if (MAP[ttl]) el.dataset.i18nOrigTitle = ttl;
      }
      if (el.dataset.i18nOrigTitle) {
        el.setAttribute("title", translateText(el.dataset.i18nOrigTitle, activeLang));
      }
    });
  }

  window.ModuleI18N = {
    translateModuleContainer,
    getSupportedCount: () => Object.keys(MAP).length,
  };
})();
