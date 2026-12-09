# Личный чат на базе Element X

Собственный мессенджер: свой сервер Matrix и своё брендированное приложение.

| Часть | Что внутри |
|---|---|
| **Android** | Форк [Element X Android](https://github.com/element-hq/element-x-android): своё название, иконка, `applicationId`, сервер зашит в приложение. Собирается в GitHub Actions. |
| **Веб / компьютер** | [Element Web](https://github.com/element-hq/element-web) со своим названием и логотипом. Можно установить как приложение из браузера. |
| **Сервер** | Docker Compose: Synapse, PostgreSQL, Matrix Authentication Service (вход и приглашения), LiveKit + lk-jwt-service (звонки), ntfy (push), Caddy (HTTPS). |

Сквозное шифрование включено по умолчанию, федерация с чужими серверами выключена, регистрация только по приглашению.

```
config.env                 ← все настройки (домены, название, ID пакета)
branding/icon.png          ← иконка 1024×1024 (PNG, лучше с прозрачным фоном)
android/brand.py           ← применяет брендинг к исходникам Element X
.github/workflows/android.yml  ← сборка и подпись APK, публикация в Releases
server/                    ← всё для сервера
```

---

## 1. Настройка

1. Впишите свои значения в [`config.env`](config.env): `APP_NAME`, `APP_ID`, `DOMAIN` и поддомены, `ACME_EMAIL`.
2. Замените `branding/icon.png` своей иконкой (квадрат 1024×1024).
   Если картинка с собственным фоном на весь квадрат — поставьте `ICON_SCALE="1.0"`.
3. Закоммитьте и отправьте изменения — GitHub соберёт новое приложение автоматически.

> `APP_ID` после первой раздачи приложения не меняйте: Android посчитает это другим приложением.

## 2. Ключ подписи Android

APK подписывается вашим ключом; им же подписываются все обновления.
**Потеряете ключ — пользователям придётся удалить приложение и поставить заново.** Храните копию в надёжном месте.

В репозитории на GitHub: *Settings → Secrets and variables → Actions → New repository secret*:

| Секрет | Значение |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | содержимое файла `release.p12.base64.txt` |
| `ANDROID_KEYSTORE_PASSWORD` | пароль хранилища |
| `ANDROID_KEY_ALIAS` | имя ключа (alias) |

## 3. Сборка приложения

*Actions → Android APK → Run workflow* (или любой push в `config.env`, `branding/`, `android/`).
Сборка идёт ~30–50 минут. Готовые APK появятся в *Releases*:
`<имя>-universal.apk` подходит для любого телефона.

Обновление на новую версию Element X: поменяйте `UPSTREAM_TAG` в `config.env`
на свежий тег из [релизов Element X](https://github.com/element-hq/element-x-android/releases).

## 4. Сервер

Требования: Linux, Docker с плагином compose, 2+ ядра, 4 ГБ ОЗУ, белый IP.

**DNS** — A-записи на IP сервера: `DOMAIN`, `matrix.`, `auth.`, `chat.`, `rtc.`, `push.`
(если основной домен занят другим сайтом — `SERVE_APEX_WELLKNOWN="false"`).

**Порты:** 80/tcp, 443/tcp, 443/udp, 7881/tcp, 50100–50200/udp.

```bash
git clone https://github.com/<you>/<repo>.git chat && cd chat/server
sudo bash setup.sh          # секреты, ключи, конфиги
sudo docker compose up -d   # запуск
sudo bash scripts/adduser.sh admin --admin   # первый пользователь
```

Проверка: откройте `https://chat.<домен>` и войдите.

### Приглашения

```bash
sudo bash scripts/invite.sh          # 1 человек, 7 дней
sudo bash scripts/invite.sh 5 30     # 5 человек, 30 дней
```

Скрипт печатает код и готовый текст для отправки. Человек нажимает «Создать аккаунт»
в приложении или на сайте и вводит код.

Прочие команды MAS: `sudo bash scripts/mas.sh manage --help`
(сброс пароля — `manage set-password`, блокировка — `manage lock-user`).

### Обновление сервера

Поменяйте теги образов в `server/compose.yml`, затем:

```bash
git pull && sudo bash setup.sh && sudo docker compose up -d
```

### Резервная копия

Всё важное — в `server/secrets/` и `server/data/`. Остановите сервисы
(`docker compose stop`) и скопируйте оба каталога.

## 5. Уведомления на Android

Приложение собрано без сервисов Google и получает push через **UnifiedPush**:

1. Установите **ntfy** (Google Play или F-Droid).
2. В ntfy: *Настройки → Сервер по умолчанию* → `https://push.<домен>`.
3. В чате: *Настройки → Уведомления* → выберите ntfy.

## Лицензия

Element X, Element Web и Synapse распространяются по AGPL-3.0. Если вы раздаёте
приложение другим людям, исходники изменений должны быть им доступны — для этого
достаточно держать этот репозиторий открытым или делиться им по запросу.
