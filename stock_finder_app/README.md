
# StockFinder (Sheets → GUI)

## Быстрый старт
1) Установите зависимости в виртуальной среде:
   ```bash
   python -m venv .venv
   . .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2) Экспортируйте переменную окружения с путём к JSON сервис-аккаунта:
   ```bash
   # Windows (PowerShell)
   $env:GOOGLE_APPLICATION_CREDENTIALS="C:\\path\\to\\samsungdemoapp-xxxx.json"
   # Linux/macOS
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/samsungdemoapp-xxxx.json"
   ```
3) Дайте доступ сервис-аккаунту к нужной таблице (share по e-mail из JSON).
4) Запуск:
   ```bash
   python main.py
   ```

## Сборка в один .exe (PyInstaller)
```bash
pip install pyinstaller
pyinstaller --name StockFinder --onefile --noconsole main.py
# или оставить консоль для логов:
# pyinstaller --name StockFinder --onefile main.py
```
Исполняемый файл будет в `dist/`. На целевой машине обязательно установить
переменную `GOOGLE_APPLICATION_CREDENTIALS` (путь к JSON ключу).

## Настройки
- Идентификатор таблицы и GID листа заданы в `app/config.py`:
  ```python
  SPREADSHEET_ID = "1IR4DzjX_8v9wtTRz-GnmLAsxv8HHO7snmnCeYM8BMAw"
  TARGET_GID = "1662940720"
  ```
- Кэш и логи пишутся в пользовательский каталог:
  - Windows: `%LOCALAPPDATA%/StockFinder/`
  - Linux: `~/.local/share/StockFinder/`
- TTL кэша можно задать переменной `STOCK_FINDER_CACHE_TTL` (сек).
- Версию приложения можно переопределить переменной `STOCK_FINDER_APP_VERSION`.
- Автообновление настраивается переменной `STOCK_FINDER_UPDATE_URL`, которая должна
  указывать на JSON с полями `version`, `download_url`, опционально `notes` и `filename`.
  При наличии новой версии файл будет скачан в каталог `~/.local/share/StockFinder/updates`
  (Windows: `%LOCALAPPDATA%/StockFinder/updates/`).

## Обратная связь
- После отправки сообщения можно нажать кнопку «Проверить ответ». Для получения
  ответа разработчику необходимо ответить в Telegram на исходное сообщение от бота
  (кнопка «Reply»). Ответы будут отображаться в приложении.

## Использование
- В поле «Артикул» введите точное значение (например, `HW-B750F/RU`).
- В поле «Город» можно указать полное имя (`Волгоград`) или код (`ВГД`). Поле необязательное.
- Результат выводится как строки `Город Магазин` для всех столбцов со значением `1`.
