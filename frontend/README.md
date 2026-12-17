# SocialCampus — Flutter Web Frontend

Yeditepe Üniversitesi kampüs sosyal ağı **SocialCampus** için geliştirilmiş tam kapsamlı Flutter Web uygulaması.

## Özellikler

- **Kimlik Doğrulama & Kulüp Hesabı Kaydı:** `@std.yeditepe.edu.tr` alan adı doğrulamalı öğrenci kaydı (`/auth/register`), JWT oturum yönetimi (`/auth/login`, `/auth/me`), özel kulüp hesabı başvurusu (`/clubs/register`) ve misafir önizleme modu.
- **Akıllı Etkinlik Akışı & Gizlilik Kalkanı:** İlgi alanı eşleşme puanı (`match_score`, `matched_tags`), kategori/etiket/tarih/katılım modu filtreleme (`/events/feed`), onaylı üyelere özel tam konum, kesin saat ve koordinat görünümü (`details_visible`), açık (`open`) ve organizatör onaylı (`request`) katılım yönetimi.
- **Öğrenci Kulüpleri & Official Club Rozeti:** Onaylı kulüpler dizini (`/clubs`), resmi kulüp filtresi (`official_only`), kulüp takibi, kulüp adına etkinlik yayınlama (`/clubs/{id}/events`) ve kulüp başvuru takibi (`/clubs/me`).
- **Gerçek Zamanlı Mesajlaşma (WebSocket + REST):** Etkinlik grup sohbet odaları (`/ws/events/{id}`) ve ortak etkinlik üyelerine özel 1-1 direkt mesajlaşma (`/ws/direct/{id}`).
- **Bildirim Merkezi:** Celery + Redis destekli anlık uygulama içi bildirimler (`/notifications`, `/notifications/unread-count`).
- **Profil, Takip & Ghost-Block:** Kişisel profil, ilgi alanları, açık/gizli profil kontrolü (`/users/me/profile`), takip ağı ve sessiz engelleme (`/blocks`).
- **Admin Paneli:** Kulüp başvurularını onaylama/reddetme ve `Official Club` rozet yönetimi (`/admin/clubs`).

## Çalıştırma

### Geliştirme Sunucusu (Port 5173)
```powershell
C:\flutter\bin\flutter.bat run -d web-server --web-hostname 127.0.0.1 --web-port 5173 --web-renderer html
```

### Üretim Derlemesi ve Sunumu (Port 5173)
```powershell
C:\flutter\bin\flutter.bat build web --web-renderer html --release
python -m http.server 5173 --bind 127.0.0.1 --directory build/web
```
