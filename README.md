# Netflix Confirm for Home Assistant

Репозиторій містить два компоненти:

- **Safe Link Clicker** — Home Assistant App для `aarch64`, який запускає Chromium
  безпосередньо на Home Assistant OS, відкриває дозволене посилання Netflix і
  натискає кнопку підтвердження.
- **Netflix Confirm** — необов'язкова HACS-інтеграція для окремого IMAP-моніторингу.
  Якщо стандартна інтеграція IMAP вже працює, встановлювати її не потрібно.

## Встановлення Safe Link Clicker з GitHub

1. У Home Assistant відкрийте **Налаштування → Застосунки → Магазин застосунків**.
2. У меню з трьома крапками відкрийте **Репозиторії**.
3. Додайте URL без `.git` і без кінцевого `/`:

   ```text
   https://github.com/yevh-k/ha-netflix-confirm
   ```

4. Оновіть магазин і встановіть **Safe Link Clicker**.
5. У конфігурації застосунку замініть `api_token` на власний випадковий секрет
   довжиною щонайменше 24 символи.
6. Запустіть застосунок.

Перше встановлення може тривати декілька хвилин, оскільки Home Assistant збирає
контейнер і завантажує Chromium для ARM64.

## Підключення до автоматизації

Якщо репозиторій додано точно за URL вище, внутрішня DNS-адреса застосунку буде:

```text
http://2116ddd9-safe-link-clicker:8000
```

Додайте у `/config/secrets.yaml` той самий секрет, що в полі `api_token`:

```yaml
safe_link_clicker_auth: "Bearer ВСТАВТЕ_ТУТ_ВАШ_ДОВГИЙ_СЕКРЕТ"
```

Додайте у `/config/configuration.yaml`:

```yaml
rest_command:
  safe_link_click:
    url: "http://2116ddd9-safe-link-clicker:8000/click"
    method: post
    headers:
      Authorization: !secret safe_link_clicker_auth
    content_type: "application/json"
    payload: >-
      {"url": {{ url | to_json }}}
    timeout: 45
```

Перевірте конфігурацію та перезапустіть Home Assistant Core.

## Автоматизація IMAP → Chromium → клік

```yaml
alias: BOT — підтвердження посилання з листа
description: Отримує HTML листа, знаходить дозволений Netflix URL і натискає кнопку
triggers:
  - trigger: event
    event_type: imap_content
conditions: []
actions:
  - action: imap.fetch_part
    data:
      entry: "{{ trigger.event.data['entry_id'] }}"
      uid: "{{ trigger.event.data['uid'] }}"
      part: "1"
    response_variable: html_message

  - variables:
      decoded_html: >-
        {{ html_message['part_data']
           | replace('=\r\n', '')
           | replace('=\n', '')
           | replace('=3D', '=')
           | replace('=3d', '=') }}

  - variables:
      raw_link: >-
        {{ decoded_html
           | regex_findall('https://www\.netflix\.com/account/update-primary-location[^\s<>"]*')
           | first
           | default('') }}

  - variables:
      link: "{{ raw_link | replace('&amp;', '&') }}"

  - choose:
      - conditions:
          - condition: template
            value_template: "{{ link | length > 0 }}"
        sequence:
          - action: rest_command.safe_link_click
            data:
              url: "{{ link }}"
            response_variable: click_result

          - action: imap.seen
            data:
              entry: "{{ trigger.event.data['entry_id'] }}"
              uid: "{{ trigger.event.data['uid'] }}"

          - action: persistent_notification.create
            data:
              title: "BOT — виконано"
              message: >-
                Посилання відкрито, кнопку натиснуто.
                HTTP {{ click_result.status | default('невідомо') }}.
    default:
      - action: persistent_notification.create
        data:
          title: "BOT — посилання не знайдено"
          message: "У HTML листа немає дозволеного посилання."
mode: queued
max: 10
```

Автоматизацію потрібно тестувати реальною подією `imap_content`. Під час звичайного
натискання **Запустити** об'єкт `trigger.event` відсутній.

## Безпека

- початкове посилання повинно мати дозволені HTTPS-домен і шлях, а редирект
  перед кліком повинен залишатися на дозволеному домені;
- запит до click-server захищений Bearer-токеном;
- повний URL із одноразовим токеном не записується в журнал;
- немає універсального селектора `button[type="submit"]`;
- сторінки входу, реєстрації, пароля й оплати блокуються перед будь-яким кліком;
- кнопка оновлення домогосподарства визначається точним атрибутом Netflix
  `data-uia="set-primary-location-action"`;
- порт не публікується в локальну мережу.

## Необов'язкова HACS-інтеграція

Для встановлення старої інтеграції відкрийте HACS, додайте цей самий репозиторій
як **Integration**, встановіть **Netflix Confirm** і перезапустіть Home Assistant.

## License

MIT
