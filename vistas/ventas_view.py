import flet as ft
from controladores.ventas_controller import (
    obtener_ventas,
    registrar_venta,
    registrar_abono,
)
from controladores.clientas_controller import obtener_clientas
from controladores.productos_controller import obtener_productos
from componentes.loader import mostrar_cargando, ocultar_cargando

def build_ventas_view(page: ft.Page) -> ft.Control:
    estado = {"filtro": "pendiente", "carrito": []}
    lista_ventas = ft.ListView(expand=True, spacing=8, padding=ft.Padding.only(bottom=80))
    fila_filtros = ft.Row(spacing=6)

    # --- Modal Registrar Nueva Venta ---
    dd_clienta = ft.Dropdown(label="Clienta *")
    dd_producto = ft.Dropdown(label="Producto", expand=True)
    txt_cantidad = ft.TextField(label="Cant.", value="1", width=70, keyboard_type=ft.KeyboardType.NUMBER, dense=True)
    txt_abono_inicial = ft.TextField(
        label="Enganche / Abono inicial ($)",
        value="0",
        keyboard_type=ft.KeyboardType.NUMBER,
        helper="Deja 0 si es fiado o pon el total si pagó de contado.",
    )
    txt_notas = ft.TextField(label="Notas (opcional)", hint_text="Ej. Entregado en su casa")
    lista_carrito = ft.Column(spacing=4)
    lbl_total_carrito = ft.Text("Total: $0.00", size=16, weight=ft.FontWeight.BOLD)
    lbl_error_venta = ft.Text("", color=ft.Colors.RED_600, size=12)

    productos_cache = {}

    def actualizar_ui_carrito():
        lista_carrito.controls.clear()
        total = 0.0
        for idx, item in enumerate(estado["carrito"]):
            subtotal = item["cantidad"] * item["precio_unitario"]
            total += subtotal

            def quitar_item(e, i=idx):
                estado["carrito"].pop(i)
                actualizar_ui_carrito()

            lista_carrito.controls.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                    border_radius=8,
                    bgcolor=ft.Colors.GREY_100,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(f"{item['cantidad']}x {item['nombre']}", size=13, expand=True),
                            ft.Text(f"${subtotal:.2f}", size=13, weight=ft.FontWeight.BOLD),
                            ft.IconButton(icon=ft.Icons.CLOSE, icon_size=16, on_click=quitar_item),
                        ],
                    ),
                )
            )
        lbl_total_carrito.value = f"Total: ${total:.2f}"
        page.update()

    def agregar_al_carrito(e):
        prod_id = dd_producto.value
        if not prod_id or prod_id not in productos_cache:
            return
        try:
            cant = int(txt_cantidad.value or 1)
            if cant <= 0:
                return
        except ValueError:
            return

        p = productos_cache[prod_id]
        estado["carrito"].append({
            "producto_id": p["id"],
            "nombre": p["nombre"],
            "cantidad": cant,
            "precio_unitario": p["precio_venta"],
            "costo_unitario": p["costo"],
        })
        txt_cantidad.value = "1"
        lbl_error_venta.value = ""
        actualizar_ui_carrito()

    def guardar_venta_click(e):
        if not estado["carrito"]:
            lbl_error_venta.value = "Agrega al menos un producto al pedido."
            page.update()
            return

        try:
            abono_ini = float(txt_abono_inicial.value or 0)
        except ValueError:
            lbl_error_venta.value = "El abono inicial debe ser un número válido."
            page.update()
            return

        clienta_id = dd_clienta.value if dd_clienta.value != "mostrador" else None
        page.pop_dialog()
        mostrar_cargando(page, "Registrando venta...")
        try:
            registrar_venta(clienta_id, estado["carrito"], abono_ini, txt_notas.value or "")
        finally:
            ocultar_cargando(page)
        cargar_lista()

    dialogo_nueva_venta = ft.AlertDialog(
        modal=True,
        title=ft.Text("Nueva venta"),
        content=ft.Container(
            width=360,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    dd_clienta,
                    ft.Row(
                        spacing=6,
                        controls=[
                            dd_producto,
                            txt_cantidad,
                            ft.IconButton(
                                icon=ft.Icons.ADD_CIRCLE,
                                icon_color=ft.Colors.BLUE_700,
                                on_click=agregar_al_carrito,
                            ),
                        ],
                    ),
                    lista_carrito,
                    ft.Divider(height=1),
                    lbl_total_carrito,
                    txt_abono_inicial,
                    txt_notas,
                    lbl_error_venta,
                ],
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
            ft.FilledButton("Guardar venta", on_click=guardar_venta_click),
        ],
    )

    def abrir_nueva_venta(e):
        estado["carrito"] = []
        lbl_error_venta.value = ""
        txt_abono_inicial.value = "0"
        txt_notas.value = ""

        # Cargar clientas frescas
        clientas = obtener_clientas()
        dd_clienta.options = [ft.dropdown.Option(key="mostrador", text="Venta mostrador (sin clienta)")] + [
            ft.dropdown.Option(key=c["id"], text=c["nombre_completo"]) for c in clientas
        ]
        dd_clienta.value = clientas[0]["id"] if clientas else "mostrador"

        # Cargar productos con stock
        productos = obtener_productos()
        productos_cache.clear()
        dd_producto.options = []
        for p in productos:
            productos_cache[p["id"]] = p
            dd_producto.options.append(
                ft.dropdown.Option(key=p["id"], text=f"{p['nombre']} (${p['precio_venta']:.0f} • {p['stock']} disp.)")
            )
        dd_producto.value = productos[0]["id"] if productos else None

        actualizar_ui_carrito()
        page.show_dialog(dialogo_nueva_venta)

    # --- Modal Registrar Abono ---
    def abrir_modal_abono(venta: dict):
        restante = venta["saldo_restante"]
        txt_monto = ft.TextField(
            label="Monto del abono ($)",
            value=f"{restante:.2f}",
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        dd_metodo = ft.Dropdown(
            label="Método de pago",
            value="efectivo",
            options=[
                ft.dropdown.Option(key="efectivo", text="Efectivo"),
                ft.dropdown.Option(key="transferencia", text="Transferencia"),
            ],
        )

        def guardar_abono_click(e):
            try:
                monto = float(txt_monto.value or 0)
            except ValueError:
                return
            if monto <= 0:
                return
            page.pop_dialog()
            mostrar_cargando(page, "Registrando abono...")
            try:
                registrar_abono(venta["id"], venta["clienta_id"], monto, dd_metodo.value or "efectivo")
            finally:
                ocultar_cargando(page)
            cargar_lista()

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Registrar abono"),
                content=ft.Column(
                    tight=True,
                    spacing=10,
                    controls=[
                        ft.Text(f"Clienta: {venta['clienta_nombre']}", weight=ft.FontWeight.W_500),
                        ft.Text(f"Saldo restante: ${restante:.2f}", color=ft.Colors.ORANGE_800, weight=ft.FontWeight.BOLD),
                        txt_monto,
                        dd_metodo,
                    ],
                ),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                    ft.FilledButton("Guardar", on_click=guardar_abono_click),
                ],
            )
        )

    # --- Tarjetas de Ventas ---
    def crear_tarjeta_venta(v: dict) -> ft.Control:
        es_pagada = v["estado"] == "pagada"
        color_bg = ft.Colors.GREEN_50 if es_pagada else ft.Colors.ORANGE_50
        color_txt = ft.Colors.GREEN_800 if es_pagada else ft.Colors.ORANGE_900
        etiqueta = "Pagada" if es_pagada else f"Resta ${v['saldo_restante']:.2f}"

        acciones = []
        if not es_pagada:
            acciones.append(
                ft.FilledButton(
                    "+ Abono",
                    on_click=lambda e, venta=v: abrir_modal_abono(venta),
                )
            )

        return ft.Card(
            content=ft.Container(
                padding=12,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=3,
                            controls=[
                                ft.Text(v["clienta_nombre"].strip(), size=15, weight=ft.FontWeight.BOLD),
                                ft.Text(f"Total: ${v['total_venta']:.2f}  •  Abonado: ${v['total_abonado']:.2f}", size=12, color=ft.Colors.GREY_700),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                    border_radius=8,
                                    bgcolor=color_bg,
                                    content=ft.Text(etiqueta, size=11, weight=ft.FontWeight.BOLD, color=color_txt),
                                ),
                            ],
                        ),
                        *acciones,
                    ],
                ),
            )
        )

    def cargar_lista():
        filtro_bd = None if estado["filtro"] == "todas" else estado["filtro"]
        ventas = obtener_ventas(filtro_estado=filtro_bd)
        lista_ventas.controls.clear()

        if not ventas:
            lista_ventas.controls.append(
                ft.Container(
                    padding=32,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.POINT_OF_SALE_OUTLINED, size=48, color=ft.Colors.GREY_400),
                            ft.Text("No hay ventas en esta sección.", color=ft.Colors.GREY_600),
                            ft.Text("Toca 'Vender' para registrar tu primera.", size=12, color=ft.Colors.GREY_500),
                        ],
                    ),
                )
            )
        else:
            for v in ventas:
                lista_ventas.controls.append(crear_tarjeta_venta(v))
        page.update()

    def seleccionar_filtro(nuevo_filtro: str):
        estado["filtro"] = nuevo_filtro
        construir_filtros()
        cargar_lista()

    def construir_filtros():
        fila_filtros.controls.clear()
        opciones = [("pendiente", "Pendientes"), ("pagada", "Pagadas"), ("todas", "Todas")]
        for clave, texto in opciones:
            fila_filtros.controls.append(
                ft.Chip(
                    label=ft.Text(texto),
                    selected=estado["filtro"] == clave,
                    on_click=lambda e, k=clave: seleccionar_filtro(k),
                )
            )

    construir_filtros()
    cargar_lista()

    return ft.Column(
        expand=True,
        spacing=10,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text("Ventas", size=24, weight=ft.FontWeight.BOLD),
                    ft.FilledButton("Vender", icon=ft.Icons.ADD_SHOPPING_CART, on_click=abrir_nueva_venta),
                ],
            ),
            fila_filtros,
            lista_ventas,
        ],
    )