# PromoGen — генератор промокодов, Excel-реестра и PDF-купонов

Промышленное приложение для Windows: создаёт уникальные промокоды, Excel-файл с двумя листами («Реестр» и «Промокоды») и PDF для печати купонов на A4 (по 2 купона на страницу).

## Требования

- Windows 10 или 11
- Python 3.11 или 3.12
- Системные шрифты Arial (`C:\Windows\Fonts\arial.ttf`, `arialbd.ttf`) для PDF

## Установка Python

Скачайте установщик с [python.org](https://www.python.org/downloads/) и отметьте опцию «Add Python to PATH». Проверка в командной строке:

```bat
python --version
```

## Подготовка окружения

В каталоге проекта выполните:

```bat
prepare_env.bat
```

Скрипт создаёт виртуальное окружение `.venv`, обновляет `pip` и устанавливает зависимости из `requirements.txt`.

Активация вручную:

```bat
.venv\Scripts\activate.bat
```

## Запуск

```bat
run.bat
```

Или после активации окружения:

```bat
python main.py --config config.json
```

Логи пишутся в `logs\run.log` (при запуске через `run.bat`) и в консоль.

## Режим test mode

Быстрая проверка без генерации 5000 кодов (2 купона, 20 промокодов, одна страница PDF):

```bat
python main.py --config config.json --test-mode
```

## Настройка `config.json`

Основные поля:

- `total_promo_codes`, `total_coupons`, `promo_codes_per_coupon` — должны удовлетворять равенству: `total_coupons * promo_codes_per_coupon == total_promo_codes`
- `promo_code_prefix`, `promo_code_length`, `code_alphabet` — формат кодов: префикс + случайная часть заданной длины из алфавита
- `output_dir`, `excel_filename`, `pdf_filename` — каталог и имена файлов
- `layout.*` — геометрия нижнего блока с QR и подписью промокода (в миллиметрах и пунктах шрифта)
- `qr_content` — режим `promo_code` или `template` и строка-шаблон с плейсхолдерами `{promo_code}`, `{coupon_id}`, `{coupon_number}`, `{product_name}`, `{brand_name}`

## Шрифты PDF

В блоке `fonts` укажите пути к TTF и уникальные имена регистрации в ReportLab. По умолчанию используются Arial. При отсутствии файла программа завершится с понятной ошибкой.

## Центральная картинка купона

Блок `coupon_image`:

- `file_path` — путь к PNG/JPG относительно каталога запуска или абсолютный
- `missing_file_behavior`: `error` — остановка, если файла нет; `skip` — купон без картинки
- `max_width_mm`, `max_height_mm` — ограничивающий прямоугольник с сохранением пропорций

**Файл `assets/coupon_center_image.png`:** если его нет, при первом запуске или при тестах он создаётся автоматически функцией `write_minimal_coupon_png_if_missing` в `src/utils.py` (простое изображение через Pillow). Вы можете заменить его своим PNG.

## Запуск тестов

```bat
.venv\Scripts\activate.bat
pytest
```

## Типовые ошибки

| Симптом | Причина |
|--------|---------|
| `Файл шрифта не найден` | Неверный путь в `fonts.regular_font_path` / `bold_font_path` |
| `Файл изображения не найден` | Нет файла по `coupon_image.file_path` и режим `error` |
| Нарушение баланса кодов | Неверные `total_promo_codes` и произведение купонов × кодов на купон |
| Некорректный JSON | Синтаксическая ошибка в `config.json` |
| `ModuleNotFoundError: src` | Запускайте из корня проекта или используйте `pytest` с `pytest.ini` |

## Зависимости

См. `requirements.txt`: openpyxl, reportlab, qrcode[pil], Pillow, pytest, pypdf (для проверки PDF в тестах).
