# Duvar Tablosu Üretici

**🇬🇧 [English README](README.md)**

Çok renkli FDM yazıcılar için iki renkli, yazılı duvar tablosu üretir. Metni, renkleri ve ölçüleri bir TOML dosyasına yazarsın. Program sana zemini 1. filamente, kabartma yazıyı 2. filamente atanmış bir **Bambu Studio 3MF** dosyası verir. Ayrıca düz STL'ler, renkli bir önizleme ve istersen fotoğraf gibi bir Blender render'ı üretir.

<p align="center">
  <img src="docs/hero.jpg" width="49%" alt="Duvarda asılı tablo">
  <img src="docs/detail.jpg" width="49%" alt="Kabartma yazının yakın çekimi">
</p>

Varsayılan tasarım Yunus Emre'nin *"İlim ilim bilmektir…"* dizesine ironik bir son ekliyor: *"…ayda 20 dolara."* Altında da on yıl boyunca kendini eve kapatıp öğrenen, tam para kazanacakken aynı bilginin 20 dolarlık bir aboneliğe dönüştüğünü gören bir gencin hikâyesi var.

## Sadece basmak mı istiyorsun?

[`examples/ilim-ilim-bilmektir.3mf`](examples/ilim-ilim-bilmektir.3mf) dosyasını indirip Bambu Studio'da aç. **1. slota** zemin rengini (örn. siyah), **2. slota** yazı rengini (örn. beyaz) tak ve dilimle. Diğer tasarımlar [Örnekler](#örnekler) bölümünde.

## Hızlı başlangıç

**Python 3.11 veya üstü** gerekir.

**Linux / macOS**
```bash
git clone https://github.com/mmucahitkaya/wall-plaque-generator.git
cd wall-plaque-generator
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python generate.py                 # config.toml'u kullanır
```

**Windows (PowerShell)**
```powershell
git clone https://github.com/mmucahitkaya/wall-plaque-generator.git
cd wall-plaque-generator
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python generate.py
```

PowerShell etkinleştirme betiğini çalıştırmazsa bir kez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` çalıştır.

Çıktılar `out/` klasörüne yazılır:

| Dosya | Ne işe yarar |
|---|---|
| `<ad>.3mf` | Bambu Studio dosyası: tek nesne, iki parça. Zemin = filament 1, kabartma = filament 2 |
| `<ad>_1_base.stl`, `<ad>_2_relief.stl` | Aynı iki parça düz STL olarak, başka slicer'lar için |
| `<ad>_preview.png` | Renkli önizleme (3MF küçük resmi olarak da kullanılır) |
| `<ad>_scene.json` | İsteğe bağlı Blender render'ı için girdi |

## Özelleştirme: yazı, renk, ölçü

`config.toml` dosyasını kopyala, kopyayı düzenle ve `python generate.py -c benim-tablom.toml` çalıştır. Tüm ayarlar dosyada açıklamalı. Başlıcaları şunlar:

| Bölüm | Anahtarlar | Not |
|---|---|---|
| `[output]` | `name`, `dir` | Dosya adı ve çıktı klasörü |
| `[plate]` | `width`, `height`, `corner_radius`, `base_thickness`, `relief_height` | mm. Kalınlıklar katman yüksekliğinin (0,2) katı olsun |
| `[colors]` | `base`, `relief`, `wall` | `"#RRGGBB"`. Önizleme, 3MF küçük resmi ve render için |
| `[[frame]]` | `inset`, `width`, `radius` | Her çerçeve çizgisi için bir blok. Çerçeve istemiyorsan hepsini sil |
| `[fonts.<ad>]` | `file`, `weight` | Herhangi bir TTF/OTF. `weight` (100–900) değişken fontlarda geçerli |
| `[[block]]` | `type`, `font`, `size`, `lines`, `gap`, `leading`, `tracking` | Yukarıdan aşağıya içerik. `type = "text"` ya da `"divider"` |
| `[layout]` | `auto_fit`, `padding`, `vertical_offset` | Çerçeveye sığmayan yazı otomatik küçültülür |
| `[keyholes]` | `enabled`, `from_top`, `spacing`, `head_diameter`, … | Arkadaki askı delikleri |
| `[printer]` | `bed_size`, `bed_center` | Varsayılanlar Bambu Lab H2S için (340 × 320 mm) |

Bir yazı bloğu şöyle görünür:

```toml
[[block]]
type = "text"
font = "body"        # [fonts.*] altında tanımlı fontlardan biri
size = 10.8          # mm cinsinden punto
gap = 19.0           # önceki bloğun son satır tabanından uzaklık
leading = 14.6       # blok içi satır aralığı
lines = [
  "Birinci satır",
  "İkinci satır",
]
```

Yazı bloğu tabloya otomatik ortalanır. Program şu durumlarda uyarı verir:
- yazı sığmadığı için küçültüldüyse,
- bazı çizgiler 0,4 mm'den inceyse, çünkü 0,4 mm nozul bunları basamaz. Gövde yazısını yaklaşık 9 mm ve üstünde tut ya da daha kalın bir ağırlık seç.

> **Renkler hakkında:** 3MF filament rengini belirlemez, onu slicer belirler. `[colors]` değerleri önizlemeyi ve render'ı etkiler. Bambu Studio'da 1. slota zemin, 2. slota kabartma rengindeki filamenti tak. Renkleri tersine çevirmek için filamentlerin yerini değiştirmen yeterli.

### Örnekler

| `config.toml` | `examples/knowledge-is-power.toml` | `examples/minimal.toml` |
|---|---|---|
| ![](docs/preview.png) | ![](docs/knowledge-is-power_preview.png) | ![](docs/minimal_preview.png) |

```bash
python generate.py -c examples/knowledge-is-power.toml
python generate.py -c examples/minimal.toml
```

## Baskı notları

- **Katman yüksekliği 0,2 mm.** 5 mm zemin 25 katman, 1,2 mm kabartma 6 katman.
- **Tek renk değişimi var**, z = 5 mm'de. Altı tamamen filament 1, üstü tamamen filament 2 olduğu için fire çok az.
- **AMS yoksa:** Bambu Studio önizlemesinde 5,0 mm'nin üstündeki ilk katmana (5,2 mm) *duraklatma / filament değişimi* ekle ve filamenti elle değiştir.
- **Yazı parçası filament 1 olarak açılırsa:** nesne listesinde *relief (filament 2)* parçasını seçip filamentini 2 yap. Slicer'ın parçaları okuyamıyorsa iki STL'yi birlikte, tek nesne ve çok parça olarak içe aktar.
- **Filament (varsayılan tasarım, %15 dolgu):** zemin için yaklaşık 170 g, yazı için 10 g.
- **Asma:** Arkada aralarında 150 mm olan iki T-kanallı anahtar deliği var. Başı en fazla 9 mm genişliğinde olan 4 mm vida kullan ve vida başını duvardan yaklaşık 2 mm dışarıda bırak. Tabloyu takıp aşağı kaydır.

## Fotoğraf render'ı (isteğe bağlı)

`render_blender.py`, Cycles ile stüdyo ışıklı bir sahne kurar: sıva duvar, sıcak ana ışık ve plastik üzerinde ince bir FDM dokusu.

<p align="center"><img src="docs/knowledge-is-power_hero.jpg" width="45%" alt="examples/knowledge-is-power.toml render'ı"></p>

```bash
# Seçenek A: Python modülü olarak Blender (sadece Python 3.13, ~400 MB)
pip install -r requirements-render.txt
python render_blender.py out/ilim-ilim-bilmektir_scene.json --shot hero

# Seçenek B: kurulu Blender 4.2+ (Python sürümü fark etmez)
blender -b -P render_blender.py -- out/ilim-ilim-bilmektir_scene.json --shot hero
```

| Çekim | Boyut |
|---|---|
| `hero` | 1080 × 1350, Instagram için 4:5 |
| `detail` | 1080 × 1080 yakın çekim |
| `front` | 1200 × 900 düz önden görünüm |

Hızlı deneme için `--scale 40 --samples 16`, ekran kartını kullanmak için `--gpu` ekle. İşlemcide tam render birkaç dakika sürer.

## Nasıl çalışıyor

- **Yazı:** HarfBuzz ile dizilir (kerning ve Türkçe karakterler doğru çıkar) ve dış hatlara çevrilir.
- **Geometri:** [manifold3d](https://github.com/elalish/manifold) ile kurulur, bu yüzden her mesh kapalı ve sağlamdır. Zemin ve kabartma, z = 5 mm'de birbirine değen iki ayrı katı parçadır.
- **3MF:** Bambu Studio'nun proje yapısını izler. İki mesh `3D/Objects/object_1.model` içinde, bileşen nesnesi `3D/3dmodel.model` içinde durur. `Metadata/model_settings.config` de parçalara 1 ve 2 numaralı `extruder` atar.

```
config.toml               varsayılan tasarım (tüm ayarlar açıklamalı)
generate.py               komut satırı: ayar -> 3MF, STL, önizleme
render_blender.py         isteğe bağlı Cycles render'ı
plaque/                   geometri, yazı, 3MF/STL çıktısı, önizleme
fonts/                    Lora (SIL Open Font License)
examples/                 ek ayar dosyaları + basmaya hazır 3MF
```

## Lisans

- **Kod:** MIT, bkz. [LICENSE](LICENSE).
- **`fonts/` içindeki Lora fontu:** © The Lora Project Authors, [SIL Open Font License 1.1](fonts/OFL.txt) ile lisanslı.
