#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script untuk testing dan verifikasi file Excel
Jalankan untuk mengecek apakah file rekap_absen.xlsx terbuat dengan benar
"""

import pandas as pd
import os

EXCEL_FILE = "rekap_absen.xlsx"

def test_excel_structure():
    """Test apakah file Excel memiliki struktur yang benar"""
    
    print("🔍 Testing struktur file Excel...")
    print(f"📁 File: {EXCEL_FILE}\n")
    
    # Cek apakah file ada
    if not os.path.exists(EXCEL_FILE):
        print("❌ File tidak ditemukan!")
        print("💡 Jalankan bot.py terlebih dahulu untuk membuat file.")
        return False
    
    try:
        # Baca file
        df = pd.read_excel(EXCEL_FILE, engine='openpyxl')
        
        # Cek kolom yang harus ada
        required_columns = [
            'Tanggal',
            'Jam',
            'Nama Teknisi',
            'Telegram ID',
            'Username',
            'Jenis Absen',
            'Latitude',
            'Longitude',
            'File ID Foto'
        ]
        
        print("✅ File berhasil dibaca!")
        print(f"📊 Jumlah kolom: {len(df.columns)}")
        print(f"📝 Jumlah baris data: {len(df)}\n")
        
        print("Kolom yang ada:")
        for i, col in enumerate(df.columns, 1):
            status = "✅" if col in required_columns else "⚠️"
            print(f"  {status} {i}. {col}")
        
        print("\n" + "="*50)
        
        # Cek missing columns
        missing = set(required_columns) - set(df.columns)
        if missing:
            print(f"❌ Kolom yang hilang: {missing}")
            return False
        
        print("✅ Semua kolom yang diperlukan ada!")
        
        # Tampilkan data jika ada
        if len(df) > 0:
            print(f"\n📋 Preview {min(5, len(df))} baris pertama:")
            print(df.head().to_string())
        else:
            print("\n📭 Belum ada data absensi.")
        
        print("\n✅ Struktur file Excel VALID!")
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def add_dummy_data():
    """Tambahkan data dummy untuk testing (opsional)"""
    from datetime import datetime
    
    print("\n🔧 Menambahkan data dummy untuk testing...")
    
    dummy_data = {
        'Tanggal': datetime.now().strftime('%Y-%m-%d'),
        'Jam': datetime.now().strftime('%H:%M:%S'),
        'Nama Teknisi': 'Test User',
        'Telegram ID': 123456789,
        'Username': '@testuser',
        'Jenis Absen': 'DATANG',
        'Latitude': -6.200000,
        'Longitude': 106.816666,
        'File ID Foto': 'AgACAgIAAxkBAAIDummy123FileID'
    }
    
    try:
        df = pd.read_excel(EXCEL_FILE, engine='openpyxl')
        new_row = pd.DataFrame([dummy_data])
        df = pd.concat([df, new_row], ignore_index=True)
        df.to_excel(EXCEL_FILE, index=False, engine='openpyxl')
        print("✅ Data dummy berhasil ditambahkan!")
        
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == '__main__':
    print("="*50)
    print("🧪 TEST SCRIPT - BOT ABSENSI TELEGRAM")
    print("="*50 + "\n")
    
    # Test struktur
    if test_excel_structure():
        print("\n" + "="*50)
        
        # Tanya user apakah ingin tambah dummy data
        response = input("\n❓ Tambahkan data dummy untuk testing? (y/n): ")
        if response.lower() == 'y':
            add_dummy_data()
            print("\n🔄 Verifikasi ulang setelah menambah data...\n")
            test_excel_structure()
    
    print("\n" + "="*50)
    print("🏁 Testing selesai!")
    print("="*50)
