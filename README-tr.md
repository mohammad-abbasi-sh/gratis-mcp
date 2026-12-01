# gratis-mcp

**Gratis** (gratis.com) için resmi olmayan, salt-okunur MCP sunucusu — Türkiye'nin 1 numaralı kişisel bakım ve kozmetik zinciri (81 ilde 800+ mağaza, 2009'dan beri, 486 marka, 19,5 milyondan fazla Gratis Kart üyesi): ürün arama, tam ürün detayı, yorumlar, kategori ürünleri, kategori ağacı, marka dizini, fiyat istatistikleri ve mağaza bulucu.

mcp-name: io.github.mohammad-abbasi-sh/gratis-mcp

## Araçlar

| Araç | Ne yapar |
| --- | --- |
| `gratis_search_products` | Ürün arama (Türkçe anahtar kelime), örn. `şampuan`, `ruj`, `güneş kremi`. Sayfa başına 24 ürün, isteğe bağlı stok filtresi. |
| `gratis_get_product` | Bir ürünün tam detayı (sayısal id, örn. `10217999`): ad, marka, güncel / liste / Gratis Kart fiyatları (TL), stok durumu, kategoriler, hacim, EAN, menşei, açıklama, özellikler, yorum özeti, görüntülenme/satış/favori sayıları, varyantlar, görseller. |
| `gratis_product_reviews` | Bir ürünün yorumları: toplam sayı, ortalama puan ve yorum listesi (puan, yorum, maskelenmiş yorumcu, tarih). |
| `gratis_category_products` | Bir kategorinin ürünleri (`gratis_list_categories` çıktısındaki id, örn. `502` Cilt Bakım), sayfalı. |
| `gratis_list_categories` | Tam iç içe kategori ağacı: 14 üst departman ve alt kategorileri. |
| `gratis_list_brands` | Marka dizini (486 marka): ad + sayısal id, isteğe bağlı ad filtresi. |
| `gratis_price_stats` | Bir arama için fiyat istatistikleri (ilk 24 sonuç): en düşük / ortanca / ortalama / en yüksek (TL), en ucuz / en pahalı, indirim oranı, en yaygın kategoriler. |
| `gratis_list_stores` | Gratis mağazaları (926 mağaza): ad, şehir, ilçe, adres, telefon, mağaza tipi, iade kabulü, koordinatlar, hafta içi çalışma saatleri. İsteğe bağlı şehir filtresi, örn. `İstanbul`. |
| `gratis_health` | Erişilebilirlik kontrolü (ana sayfa + bir arama). |

## Kurulum

Python 3.10+ gerekir. Paket PyPI'da yayınlanıyor (yayıncı kurulumu bekleniyor — aşağıya bakın); yayına girince:

```bash
uvx gratis-mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "gratis": {
      "command": "uvx",
      "args": ["gratis-mcp"]
    }
  }
}
```

Giriş yok, API anahtarı yok. Salt-okunur: sunucu yalnızca mağazanın herkese açık salt-okunur API'sini çağırır.

## Yapay zekâ ajanları için

- Arama Türkçedir: Türkçe anahtar kelimeler kullanın (`şampuan`, `ruj`). Sonuçlar `exact_match` taşır — anlamsız bir sorgu sıfır sonuç döner (`itemCount: 0`).
- Fiyatlar canlıdır ve kampanyalarla değişir. `price_try` geçerli raf fiyatıdır, `gratis_card_price_try` Gratis Kart üye fiyatıdır (genellikle ~%50 indirimli), `list_price_try` indirimsiz fiyattır. Satın almadan önce fiyatı gratis.com'da doğrulayın.
- Ürün id'leri sayısal dizelerdir (örn. `10217999`) — önce `gratis_search_products` ile bulun, sonra `gratis_get_product` / `gratis_product_reviews` için kullanın.
- Kategori id'leri `gratis_list_categories` çıktısındaki sayısal dizelerdir (örn. `502` = Cilt Bakım, `503` = Saç Bakım).
- Sunucu tarafında sıralama yoktur: sonuçlar sitenin varsayılan sırasında gelir; gerekirse dönen sayfayı istemci tarafında sıralayın.
- Her yanıt `fetched_at` (UTC) ve `source` içerir.

## Nasıl çalışır

- Tüm veriler mağazanın kendi herkese açık Retter altyapısından gelir (`api.gratis.retter.io`, proje `1oakekr4e`) — sitenin JavaScript'inin çağırdığı uç noktalar: `CALL/Search/search`, `CALL/Product/getProductDetail/<id>`, `CALL/Product/getReviews/<id>`, `CALL/Search/getCategoryTree`, `CALL/Search/getBrands`, `CALL/StoreManager/getStores/default`.
- Girdi nesnesi taşıyan GET çağrıları Retter SDK kuralını izler: girdi JSON'u anahtara göre sıralanır, JSON'a çevrilir, base64 ile kodlanır ve `data` sorgu parametresi olarak `__isbase64=true` ile gönderilir (`__culture=tr-TR` ve `__platform=WEB` ile birlikte). Düz `?query=<json>` sunucunun girdi doğrulaması tarafından reddedilir.
- Arama sayfa başına 24 ürün döner; fiyatlar kuruş cinsinden tam sayıdır (TRY'ye çevrilir), stok durumu, kategoriler, yorum sayıları ve görsel URL'leri içerir. Kategori listeleri aynı aramanın `categories` filtreli hâlidir.
- Aktarım düz HTTPS + tarayıcı kullanıcı ajanıdır (API düz isteklere HTTP 200 döner — bot duvarı yok). İstekler ~0,5 sn arayla gönderilir ve aktarım hatasında bir kez yeniden denenir.

## Uyarılar

- Gratis sık kampanya yapar: sabah görülen fiyat aynı gün değişebilir. Sunucu her zaman çekme anında API'nin döndürdüğünü verir.
- Yorum sayfalama API tarafından sunulmaz: `gratis_product_reviews` API'nin ürün için döndürdüğü yorum listesini verir.
- Açıklamalar sitede HTML'dir; sunucu bunları düz metin olarak döner (2000 karakterle sınırlı).
- Mağaza listesi büyüktür (926 mağaza) — daraltmak için `city` filtresini kullanın.

## Lisans

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kişisel ve ticari olmayan kullanım için ücretsiz; ticari kullanım için ayrı lisans gerekir.

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
