#!/usr/bin/env python3
"""
Применяет брендинг к исходникам Element X Android.

    python3 android/brand.py <путь к element-x-android>

Значения берутся из переменных окружения (их задаёт config.env):
APP_NAME, APP_ID, DOMAIN, MATRIX_HOST, WEB_HOST, ACCENT_COLOR,
ICON_BG_COLOR, ICON_SCALE. Иконка: branding/icon.png (квадрат, PNG).

Каждая правка проверяет, что нужный фрагмент найден, — если upstream
изменился, сборка упадёт с понятной ошибкой, а не соберёт «наполовину
переименованное» приложение.
"""
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def env(name, default=None):
    value = os.environ.get(name, default)
    if value is None or value == "":
        sys.exit(f"[brand] Не задана переменная {name} (см. config.env)")
    return value


def kstr(value: str) -> str:
    """Строковый литерал Kotlin."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$") + '"'


def patch(root: Path, rel: str, pattern: str, repl: str, count: int = 1, required: bool = True):
    path = root / rel
    if not path.exists():
        if required:
            sys.exit(f"[brand] Файл не найден: {rel}")
        print(f"[brand] ПРОПУЩЕНО (нет файла): {rel}")
        return
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(pattern, repl, text)
    if n != count:
        msg = f"[brand] {rel}: ожидалось замен {count}, найдено {n} для шаблона {pattern!r}"
        if required:
            sys.exit(msg)
        print(msg + " — ПРОПУЩЕНО")
        return
    path.write_text(new, encoding="utf-8")
    print(f"[brand] OK  {rel}  ({pattern[:60]})")


def keep(value: str):
    """Замена: сохранить группу 1 (префикс) и дописать value как есть."""
    return lambda m: m.group(1) + value


def reverse_host(host: str) -> str:
    return ".".join(reversed(host.strip(".").split(".")))


def color_hex(value: str) -> str:
    v = value.strip().lstrip("#")
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", v):
        sys.exit(f"[brand] Цвет должен быть в формате #RRGGBB, получено: {value}")
    return v.upper()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    up = Path(sys.argv[1]).resolve()

    app_name = env("APP_NAME")
    app_id = env("APP_ID")
    domain = env("DOMAIN")
    matrix_host = env("MATRIX_HOST")
    web_host = env("WEB_HOST")
    accent = color_hex(env("ACCENT_COLOR", "#0DBD8B"))
    icon_bg = color_hex(env("ICON_BG_COLOR", "#FFFFFF"))
    icon_scale = float(env("ICON_SCALE", "0.62"))

    if not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", app_id):
        sys.exit(f"[brand] APP_ID должен выглядеть как ru.example.chat, получено: {app_id}")

    web = f"https://{web_host}"

    # --- 1. Идентификатор, имя, OAuth-метаданные ----------------------------
    btc = "plugins/src/main/kotlin/config/BuildTimeConfig.kt"
    patch(up, btc, r'(const val APPLICATION_ID = )"[^"]*"', keep(kstr(app_id)))
    patch(up, btc, r'(const val APPLICATION_NAME = )"[^"]*"', keep(kstr(app_name)))
    # Схема redirect для OAuth = перевёрнутый хост client_uri (требование MAS)
    patch(up, btc, r"(val METADATA_HOST_REVERSED: String\? = )[^\n]*", keep(kstr(reverse_host(web_host))))
    for name, url in {
        "URL_WEBSITE": web,
        "URL_LOGO": f"{web}/brand/logo.png",
        "URL_COPYRIGHT": f"{web}/brand/terms.html",
        "URL_ACCEPTABLE_USE": f"{web}/brand/terms.html",
        "URL_PRIVACY": f"{web}/brand/privacy.html",
        "URL_POLICY": f"{web}/brand/privacy.html",
    }.items():
        patch(up, btc, rf"(val {name}: String\? = )[^\n]*", keep(kstr(url)))
    # Ссылки app.element.io нам не нужны
    patch(up, btc, r"(const val ELEMENT_LINKS_ENABLED: Boolean = )true", keep("false"))

    # --- 2. Имя приложения в текстах ----------------------------------------
    ac = "appconfig/src/main/kotlin/io/element/android/appconfig/ApplicationConfig.kt"
    patch(up, ac, r'(const val PRODUCTION_APPLICATION_NAME: String = )"[^"]*"', keep(kstr(app_name)))
    patch(up, ac, r'(const val DESKTOP_APPLICATION_NAME: String = )"[^"]*"', keep(kstr(app_name)))

    # --- 3. Цвет уведомлений -----------------------------------------------
    nc = "appconfig/src/main/kotlin/io/element/android/appconfig/NotificationConfig.kt"
    patch(up, nc, r'"#[0-9A-Fa-f]{8}"(\.toColorInt\(\))', lambda m: f'"#FF{accent}"' + m.group(1))

    # --- 4. Свой сервер «зашит» в приложение ---------------------------------
    es = "features/enterprise/impl-foss/src/main/kotlin/io/element/android/features/enterprise/impl/DefaultEnterpriseService.kt"
    provider = (
        "listOf(AccountProvider.Managed("
        f"serverName = {kstr(domain)}, "
        f"baseUrl = {kstr('https://' + matrix_host)}, "
        "canUseServerName = false))"
    )
    patch(up, es, r"(override fun accountProviderAllowList\(\): List<AccountProvider> = )emptyList\(\)", keep(provider))
    patch(up, es, r"(override fun canConnectToAnyAccountProvider\(\): Boolean = )true", keep("false"))

    # Кнопка «Создать аккаунт» при зафиксированном сервере (регистрация по приглашению в MAS)
    ob = "features/login/impl/src/main/kotlin/io/element/android/features/login/impl/screens/onboarding/OnBoardingPresenter.kt"
    patch(
        up, ob,
        r"canCreateAccount = defaultAccountProvider == null && canConnectToAnyAccountProvider && (OnBoardingConfig\.CAN_CREATE_ACCOUNT)",
        lambda m: "canCreateAccount = " + m.group(1),
        required=False,
    )

    # --- 5. Иконка -----------------------------------------------------------
    make_icons(up, REPO / "branding" / "icon.png", icon_bg, icon_scale)

    print("[brand] Готово.")


def make_icons(up: Path, src: Path, bg_hex: str, scale: float):
    from PIL import Image, ImageDraw

    res = up / "appicon/element/src"
    bg_rgb = tuple(int(bg_hex[i:i + 2], 16) for i in (0, 2, 4))

    # Фон адаптивной иконки — сплошной цвет во всех вариантах сборки
    vector = (
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    android:width="108dp" android:height="108dp"\n'
        '    android:viewportWidth="108" android:viewportHeight="108">\n'
        f'    <path android:fillColor="#{bg_hex}" android:pathData="M0,0h108v108h-108z" />\n'
        "</vector>\n"
    )
    for variant in ("debug", "nightly", "release"):
        p = res / variant / "res/drawable/ic_launcher_background.xml"
        if p.exists():
            p.write_text(vector, encoding="utf-8")
            print(f"[brand] OK  {p.relative_to(up)}")

    # Монохромный слой (тематические иконки Android 13+) НЕ удаляем:
    # на R.mipmap.ic_launcher_monochrome ссылается IconPreview.kt,
    # а adaptive-иконка — на <monochrome>. Свой силуэт генерируется ниже.

    if not src.exists():
        print("[brand] branding/icon.png не найден — оставляю иконку Element")
        return

    icon = Image.open(src).convert("RGBA")
    densities = {"mdpi": 1.0, "hdpi": 1.5, "xhdpi": 2.0, "xxhdpi": 3.0, "xxxhdpi": 4.0}
    for d, k in densities.items():
        folder = res / f"main/res/mipmap-{d}"
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("ic_launcher*"):
            old.unlink()

        fg_size = round(108 * k)
        inner = max(1, round(fg_size * scale))
        fg = Image.new("RGBA", (fg_size, fg_size), (0, 0, 0, 0))
        fg.alpha_composite(icon.resize((inner, inner), Image.LANCZOS), ((fg_size - inner) // 2, (fg_size - inner) // 2))
        fg.save(folder / "ic_launcher_foreground.png")

        # Монохромный слой: белый силуэт иконки, лаунчер сам его тонирует
        mono = Image.new("RGBA", (fg_size, fg_size), (0, 0, 0, 0))
        mono.paste((255, 255, 255, 255), (0, 0), fg.getchannel("A"))
        mono.save(folder / "ic_launcher_monochrome.png")

        # Старые лаунчеры (Android < 8): видимая часть адаптивной иконки ~72 из 108 dp
        full = Image.new("RGBA", (fg_size, fg_size), bg_rgb + (255,))
        full.alpha_composite(fg)
        crop = round(fg_size * 18 / 108)
        legacy_size = round(48 * k)
        legacy = full.crop((crop, crop, fg_size - crop, fg_size - crop)).resize((legacy_size, legacy_size), Image.LANCZOS)

        def masked(img, radius_ratio):
            mask = Image.new("L", img.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.size[0] - 1, img.size[1] - 1), radius=round(img.size[0] * radius_ratio), fill=255)
            out = Image.new("RGBA", img.size, (0, 0, 0, 0))
            out.paste(img, (0, 0), mask)
            return out

        masked(legacy, 0.18).save(folder / "ic_launcher.png")
        masked(legacy, 0.5).save(folder / "ic_launcher_round.png")
    print("[brand] OK  иконки mipmap-* сгенерированы из branding/icon.png")


if __name__ == "__main__":
    main()
