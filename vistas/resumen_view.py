import os
import tempfile
import urllib.parse
import flet as ft
from controladores.resumen_controller import obtener_resumen, obtener_todas_deudoras
from controladores.clientas_controller import obtener_plantillas_wa
from database.database import exportar_bd, importar_bd


def _tarjeta_kpi(titulo: str, valor: str, subtitulo: str, icono, color_bg, color_txt) -> ft.Control:
    return ft.Container(
        expand=True,
        padding=12,
        border_radius=12,
        bgcolor=color_bg,
        content=ft.Column(
            spacing=4,
            controls=[
                ft.Row(
                    spacing=6,
                    controls=[
                        ft.Icon(icono, size=18, color=color_txt),
                        ft.Text(titulo, size=12, weight=ft.FontWeight.W_600, color=color_txt),
                    ],
                ),
                ft.Text(valor, size=20, weight=ft.FontWeight.BOLD, color=color_txt),
                ft.Text(subtitulo, size=11, color=ft.Colors.GREY_700),
            ],
        ),
    )


def build_resumen_view(page: ft.Page) -> ft.Control:
    datos = obtener_resumen()

    def mostrar_aviso(texto: str, error: bool = False):
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(texto),
                bgcolor=ft.Colors.RED_700 if error else ft.Colors.GREEN_700,
            )
        )

    async def exportar(e):
        opciones = dict(
            dialog_title="Guardar respaldo de Ignis Control",
            file_name="ignis_control_respaldo.db",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["db"],
        )
        if page.platform.is_mobile():
            with tempfile.TemporaryDirectory() as carpeta:
                temporal = os.path.join(carpeta, "respaldo.db")
                ok, msg = exportar_bd(temporal)
                if ok:
                    with open(temporal, "rb") as f:
                        contenido = f.read()
                    if not await ft.FilePicker().save_file(src_bytes=contenido, **opciones):
                        return
                    msg = "Respaldo guardado."
        else:
            ruta = await ft.FilePicker().save_file(**opciones)
            if not ruta:
                return
            ok, msg = exportar_bd(ruta)
        mostrar_aviso(msg, error=not ok)

    async def importar(e):
        archivos = await ft.FilePicker().pick_files(
            dialog_title="Seleccionar respaldo .db",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["db"],
            allow_multiple=False,
        )
        if not archivos or not archivos[0].path:
            return
        ruta = archivos[0].path

        def confirmar(ev):
            page.pop_dialog()
            ok, msg = importar_bd(ruta)
            if ok:
                vista.controls = build_resumen_view(page).controls
                vista.update()
            mostrar_aviso(msg, error=not ok)

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("¿Reemplazar tus datos?"),
                content=ft.Text("La información actual se sustituirá por la del respaldo."),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda ev: page.pop_dialog()),
                    ft.FilledButton("Reemplazar", on_click=confirmar),
                ],
            )
        )

    async def enviar_wa_deudora(d: dict):
        tel = "".join(c for c in (d.get("telefono") or "") if c.isdigit())
        nombre_completo = f"{d['nombre']} {d['apellidos']}".strip()
        saludo_nombre = (d.get("apodo") or "").strip() or d["nombre"].strip().split(" ")[0]

        if not tel:
            page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text("Sin número"),
                    content=ft.Text(f"Agrega el teléfono de {saludo_nombre} en la pestaña Clientas para enviarle WhatsApp."),
                    actions=[ft.TextButton("Entendido", on_click=lambda e: page.pop_dialog())],
                )
            )
            return

        if len(tel) == 10:
            tel = f"52{tel}"

        plantillas = obtener_plantillas_wa()
        mensaje = (
            plantillas["wa_cobro"]
            .replace("{nombre}", saludo_nombre)
            .replace("{nombre_completo}", nombre_completo)
            .replace("{saldo}", f"{d['saldo']:.2f}")
        )
        url = f"https://wa.me/{tel}?text={urllib.parse.quote(mensaje)}"
        await ft.UrlLauncher().launch_url(url)

    def abrir_modal_deudoras(e):
        deudoras = obtener_todas_deudoras()
        lista_modal = ft.ListView(height=320, spacing=8)

        if not deudoras:
            lista_modal.controls.append(
                ft.Text("¡Excelente! Nadie tiene saldo pendiente.", color=ft.Colors.GREEN_700)
            )
        else:
            for d in deudoras:
                nombre_mostrar = (d.get("apodo") or "").strip() or f"{d['nombre']} {d['apellidos']}".strip()
                tiene_tel = bool((d.get("telefono") or "").strip())
                lista_modal.controls.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
                        border_radius=10,
                        bgcolor=ft.Colors.GREY_100,
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Column(
                                    expand=True,
                                    spacing=2,
                                    controls=[
                                        ft.Text(nombre_mostrar, size=14, weight=ft.FontWeight.BOLD),
                                        ft.Text(f"Debe ${d['saldo']:.2f}", size=12, color=ft.Colors.ORANGE_900, weight=ft.FontWeight.W_600),
                                    ],
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.CHAT_OUTLINED,
                                    icon_color=ft.Colors.GREEN_600 if tiene_tel else ft.Colors.GREY_400,
                                    tooltip="Enviar WhatsApp" if tiene_tel else "Sin teléfono registrado",
                                    on_click=lambda ev, cli=d: page.run_task(enviar_wa_deudora, cli),
                                ),
                            ],
                        ),
                    )
                )

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(f"Cobranza rápida ({len(deudoras)})"),
                content=ft.Container(width=360, content=lista_modal),
                actions=[
                    ft.FilledButton("Cerrar", on_click=lambda ev: page.pop_dialog()),
                ],
            )
        )

    # Lista corta en la tarjeta (Top 5)
    controles_deudoras = []
    if not datos["deudoras"]:
        controles_deudoras.append(
            ft.Text("¡Excelente! Nadie tiene saldo pendiente.", size=13, color=ft.Colors.GREEN_700)
        )
    else:
        for d in datos["deudoras"]:
            nombre_mostrar = (d["apodo"] or "").strip() or f"{d['nombre']} {d['apellidos']}".strip()
            controles_deudoras.append(
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(nombre_mostrar, size=13, weight=ft.FontWeight.W_500),
                        ft.Text(f"${d['saldo']:.2f}", size=13, weight=ft.FontWeight.BOLD, color=ft.Colors.ORANGE_900),
                    ],
                )
            )

    # Lista de productos por agotarse
    controles_stock = []
    if not datos["bajo_stock"]:
        controles_stock.append(
            ft.Text("Todo tu inventario tiene buena existencia.", size=13, color=ft.Colors.GREEN_700)
        )
    else:
        for p in datos["bajo_stock"]:
            etiqueta = "Agotado" if p["stock"] <= 0 else f"{p['stock']} pzas"
            color_p = ft.Colors.RED_700 if p["stock"] <= 0 else ft.Colors.ORANGE_800
            controles_stock.append(
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(p["nombre"], size=13, expand=True),
                        ft.Text(etiqueta, size=12, weight=ft.FontWeight.BOLD, color=color_p),
                    ],
                )
            )

    vista = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=12,
        controls=[
            ft.Column(
                spacing=2,
                controls=[
                    ft.Text("Mi Resumen", size=24, weight=ft.FontWeight.BOLD),
                    ft.Text("Tu balance en tiempo real.", size=12, color=ft.Colors.GREY_700),
                ],
            ),
            ft.Row(
                spacing=8,
                controls=[
                    _tarjeta_kpi(
                        "Ya cobrado",
                        f"${datos['total_cobrado']:.2f}",
                        "Dinero ya recibido",
                        ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                        ft.Colors.GREEN_50,
                        ft.Colors.GREEN_800,
                    ),
                    _tarjeta_kpi(
                        "Por cobrar",
                        f"${datos['por_cobrar']:.2f}",
                        "En cuentas pendientes",
                        ft.Icons.SCHEDULE_OUTLINED,
                        ft.Colors.ORANGE_50,
                        ft.Colors.ORANGE_900,
                    ),
                ],
            ),
            ft.Row(
                spacing=8,
                controls=[
                    _tarjeta_kpi(
                        "Vendido (mes)",
                        f"${datos['vendido_mes']:.2f}",
                        f"Total histórico: ${datos['total_vendido']:.2f}",
                        ft.Icons.TRENDING_UP,
                        ft.Colors.BLUE_50,
                        ft.Colors.BLUE_900,
                    ),
                    _tarjeta_kpi(
                        "Ganancia (mes)",
                        f"${datos['ganancia_mes']:.2f}",
                        f"Total: ${datos['ganancia_estimada']:.2f}",
                        ft.Icons.SAVINGS_OUTLINED,
                        ft.Colors.PURPLE_50,
                        ft.Colors.PURPLE_900,
                    ),
                ],
            ),
            ft.Card(
                content=ft.Container(
                    padding=12,
                    content=ft.Column(
                        spacing=6,
                        controls=[
                            ft.Text("Valor de tu stock actual", size=14, weight=ft.FontWeight.BOLD),
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text(f"{datos['total_piezas']} piezas en inventario", size=12, color=ft.Colors.GREY_700),
                                    ft.Text(f"Venta: ${datos['valor_venta_stock']:.2f}", size=13, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_800),
                                ],
                            ),
                            ft.Text(f"Costo invertido: ${datos['inversion_stock']:.2f}", size=12, color=ft.Colors.GREY_600),
                        ],
                    ),
                )
            ),
            ft.Card(
                content=ft.Container(
                    padding=12,
                    ink=True,
                    on_click=abrir_modal_deudoras,
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text("Mayores saldos pendientes", size=14, weight=ft.FontWeight.BOLD),
                                    ft.Text("Ver todas / Cobrar", size=11, color=ft.Colors.BLUE_700, weight=ft.FontWeight.W_600),
                                ],
                            ),
                            *controles_deudoras,
                        ],
                    ),
                )
            ),
            ft.Card(
                content=ft.Container(
                    padding=12,
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text("Productos por agotarse", size=14, weight=ft.FontWeight.BOLD),
                            *controles_stock,
                        ],
                    ),
                )
            ),
            ft.Card(
                content=ft.Container(
                    padding=12,
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text("Respaldo de datos", size=14, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                "Guarda una copia de tu información o recupérala si reinstalas la app.",
                                size=12,
                                color=ft.Colors.GREY_700,
                            ),
                            ft.Row(
                                spacing=8,
                                controls=[
                                    ft.OutlinedButton(
                                        "Exportar BD",
                                        icon=ft.Icons.BACKUP_OUTLINED,
                                        expand=True,
                                        on_click=exportar,
                                    ),
                                    ft.OutlinedButton(
                                        "Importar BD",
                                        icon=ft.Icons.RESTORE_OUTLINED,
                                        expand=True,
                                        on_click=importar,
                                    ),
                                ],
                            ),
                        ],
                    ),
                )
            ),
            ft.Container(height=16),
        ],
    )
    return vista