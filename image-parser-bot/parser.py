import re

def clean_lines(text:   str):
    """Bersihkan OCR text dengan menghapus noise UI"""
    lines = []
    noise_keywords = [
        "informasi pelanggan",
        "hubungi via whatsapp",
        "billing",
        "bukti kunjungan",
        "detail pelanggan aktif",
        "hubungi kami",
        "date & time check",
        "lot & long",
        "foto",
        "lihat lokasi"
    ]

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        # Skip lines that are noise
        skip = False
        for noise in noise_keywords:
            if noise.  lower() in line.lower():
                skip = True
                break

        if not skip:
            lines.append(line)

    return lines


def parse_ocr_text(text: str) -> dict:
    """Parse OCR text dari screenshot dengan ekstraksi value-based"""

    data = {
        "nama_pelanggan": "",
        "customer_id": "",
        "nomor_telepon": "",
        "email":  "",
        "tanggal_registrasi": "",
        "nama_sales": "",
        "status":   "",
        "request_pemasangan": "",
        "alamat_lengkap": "",
        "rt_rw": "",
        "patokan_alamat": "",
        "paket_internet": "",
        "biaya_langganan": ""
    }

    lines = clean_lines(text)

    # ===== NAMA PELANGGAN =====
    for line in lines:
        if re.match(r'^R\s+[A-Z]', line):
            data["nama_pelanggan"] = re.sub(r'^R\s+', '', line).strip()
            break
        elif re.match(r'^[A-Z]{2,}$', line) and len(line) < 20:
            data["nama_pelanggan"] = line
            break

    # ===== CUSTOMER ID (1 huruf A-Z + 1+ angka) =====
    # Format: X2649, A123, Z9999, dll
    for line in lines:
        match = re.search(r'\b([A-Z]\d+)\b', line)
        if match:
            customer_id = match.group(1)
            # Validasi:  minimal 1 huruf + 1 angka
            if len(customer_id) >= 2:
                data["customer_id"] = customer_id
                break

    # Fallback:  cari di seluruh text
    if not data["customer_id"]:
        match = re.search(r'([A-Z]\d+)', text)
        if match:
            data["customer_id"] = match.group(1)

    # ===== PHONE NUMBER =====
    for line in lines:
        match = re.search(r'\b(6\d{9,})\b', line)
        if match:
            data["nomor_telepon"] = match.group(1)
            break

    # ===== EMAIL =====
    for line in lines:
        if '@' in line:
            email_match = re.search(r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+)', line)
            if email_match:
                data["email"] = email_match.group(1)
                break
        elif line.strip() == '-':
            data["email"] = "-"
            break

    if not data["email"]:
        data["email"] = "-"

    # ===== TANGGAL REGISTRASI & REQUEST PEMASANGAN =====
    bulan = r"(Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember)"
    date_pattern = r'(\d{1,2}\s+' + bulan + r'\s+\d{4})'

    try:
        matches = re.findall(date_pattern, text, re.IGNORECASE)
        if matches:
            if isinstance(matches[0], tuple):
                data["tanggal_registrasi"] = matches[0][0]
            else:
                data["tanggal_registrasi"] = matches[0]

            if len(matches) > 1:
                if isinstance(matches[1], tuple):
                    data["request_pemasangan"] = matches[1][0]
                else:
                    data["request_pemasangan"] = matches[1]
    except Exception as e:
        print(f"Error parsing dates: {e}")

    # ===== NAMA SALES =====
    for line in lines:
        if line == data["nama_pelanggan"]:
            continue

        words = line.split()
        uppercase_count = sum(1 for w in words if w.isupper() and len(w) > 2)

        # Cari line dengan 2+ uppercase words dan no digit
        if uppercase_count >= 2 and len(line) > 10:
            if not any(c.isdigit() for c in line):
                data["nama_sales"] = line
                break

    # ===== STATUS =====
    for line in lines:
        if 'active' in line.lower():
            data["status"] = 'Active'
            break
        elif 'inactive' in line. lower():
            data["status"] = 'Inactive'
            break
        elif 'pending' in line.lower():
            data["status"] = 'Pending'
            break

    # ===== ALAMAT LENGKAP =====
    for line in lines:
        if ',' in line and len(line) > 20:
            # Filter status line
            if not any(keyword in line.lower() for keyword in ['status', 'active', 'rt', 'rw', 'paket']):
                data["alamat_lengkap"] = line. strip()
                break

    # ===== RT/RW =====
    for line in lines:
        match = re.search(r'(\d{2})\s*[/\\]\s*(\d{2})', line)
        if match:
            data["rt_rw"] = f"{match. group(1)} / {match.group(2)}"
            break

    # ===== PATOKAN ALAMAT =====
    for line in lines:
        if 'patokan' in line.lower():
            parts = line.lower().split('patokan')
            if len(parts) > 1:
                patokan_value = parts[1].strip()
                patokan_value = patokan_value.replace('alamat', '').strip()
                if patokan_value:
                    data["patokan_alamat"] = patokan_value
            break

    # ===== PAKET INTERNET =====
    for line in lines:
        if 'paket' in line.lower() and 'mbps' in line. lower():
            paket = line.strip()
            paket = re.sub(r'^.*paket\s+', '', paket, flags=re. IGNORECASE)
            paket = re.sub(r'^.*informasi\s+', '', paket, flags=re.IGNORECASE)
            data["paket_internet"] = paket
            break

    # ===== BIAYA LANGGANAN =====
    for line in lines:
        if 'rp' in line.lower():
            match = re.search(r'(Rp[\s\d. ]+)', line, re.IGNORECASE)
            if match:
                biaya = match.group(1).strip()
                biaya = re. sub(r'\s+', ' ', biaya)
                data["biaya_langganan"] = biaya
                break

    return data
