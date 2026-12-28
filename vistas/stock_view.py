import flet as ft
from collections import defaultdict
from controladores.productos_controller import (
    obtener_marcas,
    obtener_productos,
    agregar_producto,
    actualizar_producto,
    eliminar_producto,
    agregar_marca,
    renombrar_marca,
    eliminar_marca,
)
from componentes.loader import mostrar_cargando, ocultar_cargando

def build_stock_view(page: ft.Page) -> ft.Control:
    marcas = obtener_marcas()
    estado = {"marca_id": None, "busqueda": "", "editando_id": None}

    lista_productos = ft.ListView(expand=True, spacing=8, padding=ft.Padding.only(bottom=80))
    fila_chips = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=6)

    # --- Campos del modal Nuevo / Editar Producto ---
    txt_nombre = ft.TextField(label="Nombre del producto *", hint_text="Ej. Royal Jelly 50ml")
    dd_marca = ft.Dropdown(label="Marca *")
    txt_sku = ft.TextField(label="Clave / SKU (opcional)", hint_text="Ej. 12345")
    txt_costo = ft.TextField(label="Mi costo ($) *", keyboard_type=ft.KeyboardType.NUMBER, hint_text="0.00")
    txt_precio = ft.TextField(label="Precio venta ($) *", keyboard_type=ft.KeyboardType.NUMBER, hint_text="0.00")
    txt_stock = ft.TextField(label="Cantidad en existencia *", keyboard_type=ft.KeyboardType.NUMBER, value="1")
    lbl_error = ft.Text("", color=ft.Colors.RED_600, size=12)
    titulo_modal_prod = ft.Text("Nuevo producto")

    def refrescar_marcas_ui():
        nonlocal marcas
        marcas = sorted(obtener_marcas(), key=lambda x: x["nombre"].lower())
        dd_marca.options = [ft.dropdown.Option(key=str(m["id"]), text=m["nombre"]) for m in marcas]
        if marcas and (not dd_marca.value or not any(str(m["id"]) == dd_marca.value for m in marcas)):
            dd_marca.value = str(marcas[0]["id"])
        construir_chips()

    # --- Modal de confirmación para eliminar producto (desde la tarjeta) ---
    def confirmar_eliminar_desde_tarjeta(p: dict):
        def ejecutar_eliminacion(e):
            page.pop_dialog()  # Cierra el modal de confirmación primero
            mostrar_cargando(page, "Eliminando producto...")
            try:
                eliminar_producto(p["id"])
            finally:
                ocultar_cargando(page)
            cargar_lista()

        dialogo_confirmar = ft.AlertDialog(
            modal=True,
            title=ft.Text("¿Eliminar producto?"),
            content=ft.Text(f"Se eliminará '{p['nombre']}' de tu stock. Tus ventas pasadas se conservarán intactas."),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                ft.FilledButton(
                    "Sí, eliminar",
                    style=ft.ButtonStyle(bgcolor=ft.Colors.RED_600),
                    on_click=ejecutar_eliminacion,
                ),
            ],
        )
        page.show_dialog(dialogo_confirmar)

    # --- Modal Nuevo / Editar Producto ---
    def guardar_producto(e):
        try:
            nombre = (txt_nombre.value or "").strip()
            if not nombre:
                lbl_error.value = "Escribe el nombre del producto."
                page.update()
                return
            marca_id = int(dd_marca.value) if dd_marca.value else None
            costo = float(txt_costo.value or 0)
            precio = float(txt_precio.value or 0)
            stock = int(txt_stock.value or 0)
            sku = (txt_sku.value or "").strip()

            page.pop_dialog()  # Cierra formulario
            mostrar_cargando(page, "Guardando producto...")
            try:
                if estado["editando_id"]:
                    actualizar_producto(estado["editando_id"], nombre, marca_id, costo, precio, stock, sku)
                else:
                    agregar_producto(nombre, marca_id, costo, precio, stock, sku)
            finally:
                ocultar_cargando(page)

            estado["editando_id"] = None
            cargar_lista()
        except ValueError:
            lbl_error.value = "Revisa que costo, precio y cantidad sean números válidos."
            page.update()

    dialogo_producto = ft.AlertDialog(
        modal=True,
        title=titulo_modal_prod,
        content=ft.Container(
            height=330,
            width=360,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    txt_nombre,
                    dd_marca,
                    txt_sku,
                    ft.Row([
                        ft.Container(content=txt_costo, expand=True),
                        ft.Container(content=txt_precio, expand=True),
                    ]),
                    txt_stock,
                    lbl_error,
                ],
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
            ft.FilledButton("Guardar", on_click=guardar_producto),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )

    def abrir_nuevo_producto(e=None):
        estado["editando_id"] = None
        titulo_modal_prod.value = "Nuevo producto"
        txt_nombre.value = ""
        txt_sku.value = ""
        txt_costo.value = ""
        txt_precio.value = ""
        txt_stock.value = "1"
        lbl_error.value = ""
        if marcas:
            dd_marca.value = str(marcas[0]["id"])
        page.show_dialog(dialogo_producto)

    def abrir_editar_producto(p: dict):
        estado["editando_id"] = p["id"]
        titulo_modal_prod.value = "Editar producto"
        txt_nombre.value = p["nombre"]
        txt_sku.value = p["clave_sku"] or ""
        txt_costo.value = str(p["costo"])
        txt_precio.value = str(p["precio_venta"])
        txt_stock.value = str(p["stock"])
        dd_marca.value = str(p["marca_id"]) if p["marca_id"] else None
        lbl_error.value = ""
        page.show_dialog(dialogo_producto)

    # --- Modal Gestionar Marcas ---
    txt_nueva_marca = ft.TextField(
        label="Nueva marca",
        hint_text="Ej. Mary Kay, Natura...",
        expand=True,
        dense=True,
    )
    lista_marcas_modal = ft.ListView(height=240, spacing=6)

    def cargar_marcas_modal():
        lista_marcas_modal.controls.clear()
        for m in marcas:
            mid, mnombre = m["id"], m["nombre"]

            def abrir_renombrar(e, id_actual=mid, nombre_actual=mnombre):
                txt_edit = ft.TextField(label="Nuevo nombre", value=nombre_actual)
                def guardar_renombre(ev):
                    page.pop_dialog()
                    mostrar_cargando(page, "Actualizando marca...")
                    try:
                        renombrar_marca(id_actual, txt_edit.value or "")
                    finally:
                        ocultar_cargando(page)
                    refrescar_marcas_ui()
                    cargar_marcas_modal()
                    cargar_lista()
                page.show_dialog(
                    ft.AlertDialog(
                        title=ft.Text("Renombrar marca"),
                        content=txt_edit,
                        actions=[
                            ft.TextButton("Cancelar", on_click=lambda ev: page.pop_dialog()),
                            ft.FilledButton("Guardar", on_click=guardar_renombre),
                        ],
                    )
                )

            def borrar_marca_click(e, id_actual=mid):
                mostrar_cargando(page, "Eliminando marca...")
                try:
                    eliminar_marca(id_actual)
                    if estado["marca_id"] == id_actual:
                        estado["marca_id"] = None
                finally:
                    ocultar_cargando(page)
                refrescar_marcas_ui()
                cargar_marcas_modal()
                cargar_lista()

            lista_marcas_modal.controls.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    border_radius=8,
                    bgcolor=ft.Colors.GREY_100,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(mnombre, size=14, weight=ft.FontWeight.W_500, expand=True),
                            ft.IconButton(icon=ft.Icons.EDIT_OUTLINED, icon_size=18, tooltip="Renombrar", on_click=abrir_renombrar),
                            ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, icon_size=18, icon_color=ft.Colors.RED_400, tooltip="Eliminar", on_click=borrar_marca_click),
                        ],
                    ),
                )
            )
        page.update()

    def agregar_marca_modal(e):
        nombre_m = (txt_nueva_marca.value or "").strip()
        if not nombre_m:
            return
        mostrar_cargando(page, "Guardando marca...")
        try:
            nueva = agregar_marca(nombre_m)
        finally:
            ocultar_cargando(page)
        if nueva:
            txt_nueva_marca.value = ""
            refrescar_marcas_ui()
            cargar_marcas_modal()

    dialogo_gestionar_marcas = ft.AlertDialog(
        modal=True,
        title=ft.Text("Gestionar marcas"),
        content=ft.Container(
            width=360,
            content=ft.Column(
                tight=True,
                spacing=10,
                controls=[
                    ft.Row([
                        txt_nueva_marca,
                        ft.IconButton(icon=ft.Icons.ADD_CIRCLE, icon_color=ft.Colors.BLUE_700, on_click=agregar_marca_modal),
                    ]),
                    ft.Divider(height=1),
                    lista_marcas_modal,
                ],
            ),
        ),
        actions=[
            ft.FilledButton("Listo", on_click=lambda e: page.pop_dialog()),
        ],
    )

    def abrir_gestionar_marcas(e):
        cargar_marcas_modal()
        page.show_dialog(dialogo_gestionar_marcas)

    # --- Renderizado de tarjetas (con botón Eliminar y toque para Editar) ---
    def crear_tarjeta(p: dict) -> ft.Control:
        ganancia = p["precio_venta"] - p["costo"]
        sin_stock = p["stock"] <= 0
        color_bg_stock = ft.Colors.RED_50 if sin_stock else ft.Colors.GREEN_50
        color_txt_stock = ft.Colors.RED_700 if sin_stock else ft.Colors.GREEN_800
        etiqueta_stock = "Agotado" if sin_stock else f"{p['stock']} pzas"

        return ft.Card(
            margin=ft.Margin.symmetric(horizontal=4, vertical=3),
            content=ft.Container(
                padding=10,
                ink=True,
                on_click=lambda e, prod=p: abrir_editar_producto(prod),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=2,
                            controls=[
                                ft.Text(p["nombre"], size=15, weight=ft.FontWeight.BOLD),
                                ft.Row(
                                    spacing=8,
                                    controls=[
                                        ft.Text(f"Venta: ${p['precio_venta']:.2f}", size=12, color=ft.Colors.GREY_800),
                                        ft.Text(f"• Ganancia: ${ganancia:.2f}", size=12, color=ft.Colors.GREEN_700),
                                        ft.Text(f"• SKU: {p['clave_sku']}" if p["clave_sku"] else "", size=11, color=ft.Colors.GREY_600),
                                    ],
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=2,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                                    border_radius=12,
                                    bgcolor=color_bg_stock,
                                    content=ft.Text(etiqueta_stock, size=11, weight=ft.FontWeight.BOLD, color=color_txt_stock),
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE,
                                    icon_size=20,
                                    icon_color=ft.Colors.RED_400,
                                    tooltip="Eliminar producto",
                                    on_click=lambda e, prod=p: confirmar_eliminar_desde_tarjeta(prod),
                                ),
                            ],
                        ),
                    ],
                ),
            ),
        )

    def cargar_lista():
        productos = obtener_productos(busqueda=estado["busqueda"], marca_id=estado["marca_id"])
        lista_productos.controls.clear()

        if not productos:
            lista_productos.controls.append(
                ft.Container(
                    padding=32,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.INVENTORY_2_OUTLINED, size=48, color=ft.Colors.GREY_400),
                            ft.Text("No hay productos aquí todavía.", color=ft.Colors.GREY_600),
                            ft.Text("Toca 'Agregar' para registrar tu primero.", size=12, color=ft.Colors.GREY_500),
                        ],
                    ),
                )
            )
            page.update()
            return

        # Agrupar por marca (ya vienen ordenados alfabéticamente)
        grupos = defaultdict(list)
        for p in productos:
            categoria = p["marca_nombre"] or "Sin marca"
            grupos[categoria].append(p)

        # Renderizar acordeones en orden alfabético
        for categoria in sorted(grupos.keys(), key=lambda x: x.lower()):
            items = grupos[categoria]
            tarjetas = [crear_tarjeta(p) for p in items]
            lista_productos.controls.append(
                ft.ExpansionTile(
                    title=ft.Text(f"{categoria} ({len(items)})", weight=ft.FontWeight.BOLD, size=15),
                    expanded=bool(estado["busqueda"] or estado["marca_id"]),
                    controls=tarjetas,
                )
            )

        page.update()

    # --- Buscador y Filtros ---
    def al_buscar(e):
        estado["busqueda"] = e.control.value or ""
        cargar_lista()

    def seleccionar_marca(marca_id):
        estado["marca_id"] = marca_id
        construir_chips()
        cargar_lista()

    def construir_chips():
        fila_chips.controls.clear()
        fila_chips.controls.append(
            ft.Chip(
                label=ft.Text("Todas"),
                selected=estado["marca_id"] is None,
                on_click=lambda e: seleccionar_marca(None),
            )
        )
        for m in marcas:
            mid = m["id"]
            fila_chips.controls.append(
                ft.Chip(
                    label=ft.Text(m["nombre"]),
                    selected=estado["marca_id"] == mid,
                    on_click=lambda e, id_actual=mid: seleccionar_marca(id_actual),
                )
            )

    refrescar_marcas_ui()
    cargar_lista()

    return ft.Column(
        expand=True,
        spacing=10,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("Mi Inventario", size=24, weight=ft.FontWeight.BOLD),
                    ft.Row(
                        spacing=4,
                        controls=[
                            ft.IconButton(
                                icon=ft.Icons.SETTINGS_OUTLINED,
                                tooltip="Gestionar marcas",
                                on_click=abrir_gestionar_marcas,
                            ),
                            ft.FilledButton("Agregar", icon=ft.Icons.ADD, on_click=abrir_nuevo_producto),
                        ],
                    ),
                ],
            ),
            ft.TextField(
                width= 400,
                hint_text="Buscar por nombre, marca o clave...",
                prefix_icon=ft.Icons.SEARCH,
                border_radius=12,
                dense=True,
                on_change=al_buscar,
            ),
            fila_chips,
            lista_productos,
        ],
    )