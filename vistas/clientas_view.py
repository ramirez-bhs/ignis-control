import urllib.parse
import flet as ft
from controladores.clientas_controller import (
    obtener_clientas,
    agregar_clienta,
    actualizar_clienta,
    eliminar_clienta,
    obtener_plantillas_wa,
    guardar_plantillas_wa,
)
from componentes.loader import mostrar_cargando, ocultar_cargando


def build_clientas_view(page: ft.Page) -> ft.Control:
    estado = {"busqueda": "", "editando_id": None}
    lista_clientas = ft.ListView(expand=True, spacing=8, padding=ft.Padding.only(bottom=80))

    # --- Campos del modal Nueva / Editar Clienta ---
    txt_nombre = ft.TextField(label="Nombre(s) *", hint_text="Ej. María Guadalupe")
    txt_apellidos = ft.TextField(label="Apellidos", hint_text="Ej. Hernández López")
    txt_apodo = ft.TextField(
        label="¿Cómo prefiere que le digan?",
        hint_text="Ej. Lupita (se usa en WhatsApp)",
    )
    txt_telefono = ft.TextField(
        label="WhatsApp / Teléfono (10 dígitos)",
        hint_text="Ej. 2221234567",
        keyboard_type=ft.KeyboardType.PHONE,
    )
    txt_direccion = ft.TextField(
        label="Dirección / Referencia",
        hint_text="Ej. Col. Centro, portón café",
    )
    txt_dia_pago = ft.TextField(
        label="Día de pago preferido",
        hint_text="Ej. Sábados, quincenas...",
    )
    txt_notas = ft.TextField(
        label="Notas (opcional)",
        hint_text="Ej. Le gustan los perfumes dulces",
        multiline=True,
        min_lines=2,
        max_lines=3,
    )
    lbl_error = ft.Text("", color=ft.Colors.RED_600, size=12)
    titulo_modal = ft.Text("Nueva clienta")

    def guardar_clienta(e):
        nombre = (txt_nombre.value or "").strip()
        if not nombre:
            lbl_error.value = "Escribe el nombre de la clienta."
            page.update()
            return

        datos = dict(
            nombre=nombre,
            apellidos=txt_apellidos.value or "",
            apodo=txt_apodo.value or "",
            telefono=txt_telefono.value or "",
            direccion=txt_direccion.value or "",
            dia_pago=txt_dia_pago.value or "",
            notas=txt_notas.value or "",
        )

        page.pop_dialog()
        mostrar_cargando(page, "Guardando clienta...")
        try:
            if estado["editando_id"]:
                actualizar_clienta(estado["editando_id"], **datos)
            else:
                agregar_clienta(**datos)
        finally:
            ocultar_cargando(page)

        estado["editando_id"] = None
        cargar_lista()

    dialogo_clienta = ft.AlertDialog(
        modal=True,
        title=titulo_modal,
        content=ft.Container(
            height=480,
            width=360,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    txt_nombre,
                    txt_apellidos,
                    txt_apodo,
                    txt_telefono,
                    txt_direccion,
                    txt_dia_pago,
                    txt_notas,
                    lbl_error,
                ],
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
            ft.FilledButton("Guardar", on_click=guardar_clienta),
        ],
    )

    # --- Modal para personalizar mensajes de WhatsApp ---
    DEFAULT_WA_COBRO = "Hola {nombre}, te comparto el resumen de tu saldo pendiente de ${saldo} de tus productos. ¡Muchas gracias!"
    DEFAULT_WA_SALUDO = "¡Hola {nombre}! Te saludo para compartirte novedades y catálogos de la temporada."

    txt_wa_cobro = ft.TextField(
        label="Mensaje de cobro (con saldo pendiente)",
        multiline=True,
        min_lines=3,
        max_lines=5,
    )
    lbl_preview_cobro = ft.Text("", size=12, color=ft.Colors.GREEN_900)

    txt_wa_saludo = ft.TextField(
        label="Mensaje de saludo / catálogo",
        multiline=True,
        min_lines=3,
        max_lines=5,
    )
    lbl_preview_saludo = ft.Text("", size=12, color=ft.Colors.GREEN_900)

    def actualizar_previews(e=None):
        cobro = txt_wa_cobro.value or ""
        lbl_preview_cobro.value = (
            cobro
            .replace("{nombre}", "Lupita")
            .replace("{nombre_completo}", "María Guadalupe Hernández")
            .replace("{saldo}", "350.00")
        ) or "Escribe tu mensaje arriba..."

        saludo = txt_wa_saludo.value or ""
        lbl_preview_saludo.value = (
            saludo
            .replace("{nombre}", "Lupita")
            .replace("{nombre_completo}", "María Guadalupe Hernández")
        ) or "Escribe tu mensaje arriba..."
        page.update()

    txt_wa_cobro.on_change = actualizar_previews
    txt_wa_saludo.on_change = actualizar_previews

    def insertar_variable(campo: ft.TextField, variable: str):
        actual = campo.value or ""
        separador = "" if (not actual or actual.endswith((" ", "\n", "$"))) else " "
        campo.value = f"{actual}{separador}{variable}"
        actualizar_previews()

    def _chip_variable(texto: str, variable: str, campo: ft.TextField):
        return ft.Chip(
            label=ft.Text(texto, size=11),
            on_click=lambda e: insertar_variable(campo, variable),
        )

    def restaurar_defaults(e):
        txt_wa_cobro.value = DEFAULT_WA_COBRO
        txt_wa_saludo.value = DEFAULT_WA_SALUDO
        actualizar_previews()

    def guardar_config_wa(e):
        page.pop_dialog()
        mostrar_cargando(page, "Guardando mensajes...")
        try:
            guardar_plantillas_wa(txt_wa_cobro.value or "", txt_wa_saludo.value or "")
        finally:
            ocultar_cargando(page)

    dialogo_wa_config = ft.AlertDialog(
        modal=True,
        title=ft.Text("Mensajes de WhatsApp"),
        content=ft.Container(
            width=360,
            height=460,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    ft.Text(
                        "Toca los botones para agregar el nombre o el saldo automáticamente:",
                        size=12,
                        color=ft.Colors.GREY_700,
                    ),
                    txt_wa_cobro,
                    ft.Row(
                        wrap=True,
                        spacing=6,
                        run_spacing=6,
                        controls=[
                            _chip_variable("+ Apodo / Nombre", "{nombre}", txt_wa_cobro),
                            _chip_variable("+ Nombre completo", "{nombre_completo}", txt_wa_cobro),
                            _chip_variable("+ Saldo", "${saldo}", txt_wa_cobro),
                        ],
                    ),
                    ft.Container(
                        padding=10,
                        border_radius=10,
                        bgcolor=ft.Colors.GREEN_50,
                        content=ft.Column(
                            spacing=2,
                            controls=[
                                ft.Text("Así le llegará (ejemplo):", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_800),
                                lbl_preview_cobro,
                            ],
                        ),
                    ),
                    ft.Divider(),
                    txt_wa_saludo,
                    ft.Row(
                        wrap=True,
                        spacing=6,
                        run_spacing=6,
                        controls=[
                            _chip_variable("+ Apodo / Nombre", "{nombre}", txt_wa_saludo),
                            _chip_variable("+ Nombre completo", "{nombre_completo}", txt_wa_saludo),
                        ],
                    ),
                    ft.Container(
                        padding=10,
                        border_radius=10,
                        bgcolor=ft.Colors.GREEN_50,
                        content=ft.Column(
                            spacing=2,
                            controls=[
                                ft.Text("Así le llegará (ejemplo):", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_800),
                                lbl_preview_saludo,
                            ],
                        ),
                    ),
                    ft.TextButton(
                        "Restaurar mensajes originales",
                        icon=ft.Icons.RESTORE,
                        on_click=restaurar_defaults,
                    ),
                ],
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
            ft.FilledButton("Guardar", on_click=guardar_config_wa),
        ],
    )

    def abrir_config_wa(e):
        plantillas = obtener_plantillas_wa()
        txt_wa_cobro.value = plantillas["wa_cobro"]
        txt_wa_saludo.value = plantillas["wa_saludo"]
        actualizar_previews()
        page.show_dialog(dialogo_wa_config)

    def abrir_nueva(e=None):
        estado["editando_id"] = None
        titulo_modal.value = "Nueva clienta"
        txt_nombre.value = ""
        txt_apellidos.value = ""
        txt_apodo.value = ""
        txt_telefono.value = ""
        txt_direccion.value = ""
        txt_dia_pago.value = ""
        txt_notas.value = ""
        lbl_error.value = ""
        page.show_dialog(dialogo_clienta)

    def abrir_editar(c: dict):
        estado["editando_id"] = c["id"]
        titulo_modal.value = "Editar clienta"
        txt_nombre.value = c["nombre"] or ""
        txt_apellidos.value = c.get("apellidos") or ""
        txt_apodo.value = c.get("apodo") or ""
        txt_telefono.value = c["telefono"] or ""
        txt_direccion.value = c.get("direccion") or ""
        txt_dia_pago.value = c.get("dia_pago") or ""
        txt_notas.value = c["notas"] or ""
        lbl_error.value = ""
        page.show_dialog(dialogo_clienta)

    def confirmar_eliminar(c: dict):
        def ejecutar(e):
            page.pop_dialog()
            mostrar_cargando(page, "Eliminando clienta...")
            try:
                eliminar_clienta(c["id"])
            finally:
                ocultar_cargando(page)
            cargar_lista()

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("¿Eliminar clienta?"),
                content=ft.Text(f"Se eliminará a '{c['nombre_completo']}' de tu directorio."),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                    ft.FilledButton(
                        "Sí, eliminar",
                        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_600),
                        on_click=ejecutar,
                    ),
                ],
            )
        )

    async def abrir_whatsapp(c: dict):
        tel = (c["telefono"] or "").strip()
        if not tel:
            page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text("Sin número"),
                    content=ft.Text(f"Agrega el teléfono de {c['saludo_nombre']} para poder enviarle WhatsApp."),
                    actions=[ft.TextButton("Entendido", on_click=lambda e: page.pop_dialog())],
                )
            )
            return

        if len(tel) == 10:
            tel = f"52{tel}"

        saldo = c["saldo_pendiente"]
        plantillas = obtener_plantillas_wa()
        plantilla = plantillas["wa_cobro"] if saldo > 0 else plantillas["wa_saludo"]
        mensaje = (
            plantilla
            .replace("{nombre}", c["saludo_nombre"])
            .replace("{nombre_completo}", c["nombre_completo"])
            .replace("{saldo}", f"{saldo:.2f}")
        )

        url = f"https://wa.me/{tel}?text={urllib.parse.quote(mensaje)}"
        await ft.UrlLauncher().launch_url(url)

    def crear_tarjeta(c: dict) -> ft.Control:
        saldo = c["saldo_pendiente"]
        debe = saldo > 0
        color_bg = ft.Colors.ORANGE_50 if debe else ft.Colors.GREEN_50
        color_txt = ft.Colors.ORANGE_900 if debe else ft.Colors.GREEN_800
        etiqueta = f"Debe ${saldo:.2f}" if debe else "Al corriente"

        subtitulo = c["telefono"] or "Sin teléfono"
        if c.get("dia_pago"):
            subtitulo += f"  •  Paga: {c['dia_pago']}"

        return ft.Card(
            content=ft.Container(
                padding=12,
                ink=True,
                on_click=lambda e, cli=c: abrir_editar(cli),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=3,
                            controls=[
                                ft.Row(
                                    spacing=6,
                                    controls=[
                                        ft.Text(c["nombre_completo"], size=15, weight=ft.FontWeight.BOLD),
                                        ft.Text(f"({c['apodo']})" if c.get("apodo") else "", size=12, color=ft.Colors.GREY_600),
                                    ],
                                ),
                                ft.Text(subtitulo, size=12, color=ft.Colors.GREY_700),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                    border_radius=8,
                                    bgcolor=color_bg,
                                    content=ft.Text(etiqueta, size=11, weight=ft.FontWeight.BOLD, color=color_txt),
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=0,
                            controls=[
                                ft.IconButton(
                                    icon=ft.Icons.CHAT_OUTLINED,
                                    icon_color=ft.Colors.GREEN_600,
                                    tooltip="Enviar WhatsApp",
                                    on_click=lambda e, cli=c: page.run_task(abrir_whatsapp, cli),
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE,
                                    icon_color=ft.Colors.RED_400,
                                    tooltip="Eliminar clienta",
                                    on_click=lambda e, cli=c: confirmar_eliminar(cli),
                                ),
                            ],
                        ),
                    ],
                ),
            )
        )

    def cargar_lista():
        clientas = obtener_clientas(busqueda=estado["busqueda"])
        lista_clientas.controls.clear()
        if not clientas:
            lista_clientas.controls.append(
                ft.Container(
                    padding=32,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.PEOPLE_OUTLINE, size=48, color=ft.Colors.GREY_400),
                            ft.Text("No tienes clientas registradas.", color=ft.Colors.GREY_600),
                            ft.Text("Toca 'Agregar' para registrar la primera.", size=12, color=ft.Colors.GREY_500),
                        ],
                    ),
                )
            )
        else:
            for c in clientas:
                lista_clientas.controls.append(crear_tarjeta(c))
        page.update()

    def al_buscar(e):
        estado["busqueda"] = e.control.value or ""
        cargar_lista()

    cargar_lista()

    return ft.Column(
        expand=True,
        spacing=10,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("Clientas", size=24, weight=ft.FontWeight.BOLD),
                    ft.Row(
                        spacing=4,
                        controls=[
                            ft.IconButton(
                                icon=ft.Icons.SETTINGS_OUTLINED,
                                tooltip="Personalizar mensajes de WhatsApp",
                                on_click=abrir_config_wa,
                            ),
                            ft.FilledButton("Agregar", icon=ft.Icons.PERSON_ADD, on_click=abrir_nueva),
                        ],
                    ),
                ],
            ),
            ft.TextField(
                width=400,
                hint_text="Buscar por nombre, apellido, apodo o teléfono...",
                prefix_icon=ft.Icons.SEARCH,
                border_radius=12,
                dense=True,
                on_change=al_buscar,
            ),
            lista_clientas,
        ],
    )