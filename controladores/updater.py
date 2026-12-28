import json
import ssl
import urllib.request
import certifi
import flet as ft

APP_VERSION = "1.0.4"  
GITHUB_REPO = "ramirez-bhs/ignis-control"

def _parse_version(v: str) -> tuple[int, ...]:
    limpia = v.strip().lower().lstrip("v")
    partes = []
    for p in limpia.split("."):
        try:
            partes.append(int(p))
        except ValueError:
            partes.append(0)
    return tuple(partes)

def buscar_actualizacion() -> dict | None:
    """Consulta GitHub Releases y devuelve info si hay una versión más nueva."""
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "IgnisControl"},
    )
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as ex:
        print(f"[UPDATER ERROR] {ex}")
        return None

    tag = data.get("tag_name", "")
    if not tag or _parse_version(tag) <= _parse_version(APP_VERSION):
        return None

    apk_url = data.get("html_url", "")
    for asset in data.get("assets", []):
        if asset.get("name", "").endswith(".apk"):
            apk_url = asset.get("browser_download_url", apk_url)
            break

    return {
        "version": tag,
        "notas": (data.get("body") or "Mejoras y correcciones.").strip(),
        "url": apk_url,
    }

def verificar_y_avisar(page: ft.Page):
    info = buscar_actualizacion()
    if not info:
        return

    async def descargar(e):
        page.pop_dialog()
        await ft.UrlLauncher().launch_url(info["url"])

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(f"Nueva versión {info['version']}"),
            content=ft.Column(
                tight=True,
                spacing=8,
                controls=[
                    ft.Text(f"Tienes la v{APP_VERSION}. Hay una actualización disponible:"),
                    ft.Text(info["notas"], size=12, color=ft.Colors.GREY_700),
                    ft.Text(
                        "Tus datos (stock, clientas y ventas) NO se borran al actualizar.",
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.GREEN_800,
                    ),
                ],
            ),
            actions=[
                ft.TextButton("Más tarde", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton("Descargar APK", on_click=lambda e: page.run_task(descargar, e)),
            ],
        )
    )