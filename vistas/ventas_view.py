import flet as ft
from controladores.ventas_controller import (
    obtener_ventas,
    registrar_venta,
    registrar_abono,
    obtener_detalle_ventas_clienta,
)
from controladores.clientas_controller import obtener_clientas
from controladores.productos_controller import obtener_productos
from componentes.loader import mostrar_cargando, ocultar_cargando


def build_ventas_view(page: ft.Page) -> ft.Control:
    estado = {"filtro": "pendiente", "carrito": []}
    lista_ventas = ft.ListView(expand=True, spacing=8, padding=ft.Padding.only(bottom=80))
    fila_filtros = ft.Row(spacing=6)

    # --- Modal Registrar Nueva Venta ---
    txt_buscar_clienta = ft.TextField(
        label="Buscar clienta (nombre o teléfono)",
        hint_text="Ej. Lupita, 222123...",
        prefix_icon=ft.Icons.PERSON_SEARCH,
        dense=True,
    )
    dd_clienta = ft.Dropdown(label="Clienta *", dense=True)

    dd_marca = ft.Dropdown(label="1. Elige una marca", dense=True)
    txt_buscar_prod = ft.TextField(
        label="2. Buscar SKU o nombre (de esta marca)",
        hint_text="Ej. 1234, labial...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        disabled=True,
    )
    dd_producto = ft.Dropdown(
        label="3. Producto",
        expand=True,
        dense=True,
        disabled=True,
    )
    txt_cantidad = ft.TextField(
        label="Cant.",
        value="1",
        width=65,
        keyboard_type=ft.KeyboardType.NUMBER,
        dense=True,
    )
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

    todas_clientas: list[dict] = []
    todos_productos: list[dict] = []
    productos_cache: dict[str, dict] = {}

    def _obtener_nombre_marca(p: dict) -> str:
        return (p.get("marca_nombre") or p.get("marca") or "Sin marca").strip() or "Sin marca"

    def filtrar_clientas_dropdown(e=None):
        texto = (txt_buscar_clienta.value or "").strip().lower()
        filtradas = []
        for c in todas_clientas:
            if not texto:
                filtradas.append(c)
                continue
            nombre_c = (c.get("nombre_completo") or c.get("nombre") or "").lower()
            apodo_c = (c.get("apodo") or "").lower()
            tel_c = str(c.get("telefono") or "").lower()
            if texto in nombre_c or texto in apodo_c or texto in tel_c:
                filtradas.append(c)

        opciones = [ft.dropdown.Option(key="mostrador", text="Venta mostrador (sin clienta)")]
        for c in filtradas:
            tel_txt = f" • {c['telefono']}" if c.get("telefono") else ""
            opciones.append(ft.dropdown.Option(key=c["id"], text=f"{c['nombre_completo']}{tel_txt}"))

        dd_clienta.options = opciones
        dd_clienta.value = filtradas[0]["id"] if filtradas else "mostrador"
        if e is not None:
            page.update()

    txt_buscar_clienta.on_change = filtrar_clientas_dropdown

    def filtrar_productos_dropdown(e=None):
        marca_sel = dd_marca.value
        if not marca_sel:
            txt_buscar_prod.disabled = True
            dd_producto.disabled = True
            dd_producto.options = []
            dd_producto.value = None
            if e is not None:
                page.update()
            return

        txt_buscar_prod.disabled = False
        dd_producto.disabled = False
        texto = (txt_buscar_prod.value or "").strip().lower()

        filtrados = []
        for p in todos_productos:
            if _obtener_nombre_marca(p) != marca_sel:
                continue
            if texto:
                nombre_p = (p.get("nombre") or "").lower()
                sku_p = str(p.get("clave_sku") or p.get("sku") or "").lower()
                if texto not in nombre_p and texto not in sku_p:
                    continue
            filtrados.append(p)

        dd_producto.options = []
        for p in filtrados:
            sku = str(p.get("clave_sku") or p.get("sku") or "").strip()
            prefijo_sku = f"[{sku}] " if sku else ""
            dd_producto.options.append(
                ft.dropdown.Option(
                    key=p["id"],
                    text=f"{prefijo_sku}{p['nombre']} (${p['precio_venta']:.0f} • {p['stock']} disp.)",
                )
            )

        dd_producto.value = filtrados[0]["id"] if filtrados else None
        if e is not None:
            page.update()

    def al_cambiar_marca(e):
        txt_buscar_prod.value = ""
        filtrar_productos_dropdown(e)

    dd_marca.on_select = al_cambiar_marca
    txt_buscar_prod.on_change = filtrar_productos_dropdown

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
            height=520,
            width=360,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    txt_buscar_clienta,
                    dd_clienta,
                    ft.Divider(height=1),
                    dd_marca,
                    txt_buscar_prod,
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
        txt_buscar_clienta.value = ""
        txt_buscar_prod.value = ""

        todas_clientas.clear()
        todas_clientas.extend(obtener_clientas())
        filtrar_clientas_dropdown()

        todos_productos.clear()
        productos_cache.clear()
        productos = obtener_productos()
        marcas_unicas = sorted({_obtener_nombre_marca(p) for p in productos})
        for p in productos:
            todos_productos.append(p)
            productos_cache[p["id"]] = p

        dd_marca.options = [ft.dropdown.Option(key=m, text=m) for m in marcas_unicas]
        dd_marca.value = None

        filtrar_productos_dropdown()
        actualizar_ui_carrito()
        page.show_dialog(dialogo_nueva_venta)

    # --- Modal Registrar Abono ---
    def abrir_modal_abono(venta: dict, nombre_clienta: str):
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
                        ft.Text(f"Clienta: {nombre_clienta}", weight=ft.FontWeight.W_500),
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

    # --- Modal Detalle / Estado de Cuenta por Clienta ---
    def abrir_detalle_clienta(grupo: dict):
        clienta_id = grupo["clienta_id"]
        nombre = grupo["clienta_nombre"]
        detalle = obtener_detalle_ventas_clienta(clienta_id)

        bloques = []
        for v in detalle:
            es_pagada = v["estado"] == "pagada"
            color_bg = ft.Colors.GREEN_50 if es_pagada else ft.Colors.ORANGE_50
            color_txt = ft.Colors.GREEN_800 if es_pagada else ft.Colors.ORANGE_900
            fecha_corta = (v.get("fecha") or "")[:10]

            items_ui = []
            for it in v["items"]:
                sub = it["cantidad"] * it["precio_unitario"]
                items_ui.append(
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                f"[{it['marca_nombre']}] {it['cantidad']}x {it['producto_nombre']}",
                                size=12,
                                expand=True,
                            ),
                            ft.Text(f"${sub:.2f}", size=12, weight=ft.FontWeight.W_600),
                        ],
                    )
                )

            abonos_ui = []
            if v["abonos"]:
                abonos_ui.append(ft.Text("Abonos:", size=11, weight=ft.FontWeight.BOLD, color=ft.Colors.GREY_700))
                for ab in v["abonos"]:
                    f_ab = (ab.get("fecha") or "")[:10]
                    abonos_ui.append(
                        ft.Text(f"• {f_ab}: ${ab['monto']:.2f}", size=11, color=ft.Colors.GREEN_800)
                    )

            btn_abonar = (
                [
                    ft.FilledButton(
                        "+ Abono",
                        on_click=lambda e, venta=v, n=nombre: (
                            page.pop_dialog(),
                            abrir_modal_abono(venta, n),
                        ),
                    )
                ]
                if not es_pagada and clienta_id
                else []
            )

            bloques.append(
                ft.Container(
                    padding=10,
                    border_radius=10,
                    bgcolor=ft.Colors.GREY_100,
                    content=ft.Column(
                        spacing=4,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text(f"Venta {fecha_corta}", size=13, weight=ft.FontWeight.BOLD),
                                    ft.Container(
                                        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                        border_radius=8,
                                        bgcolor=color_bg,
                                        content=ft.Text(
                                            "Pagada" if es_pagada else f"Resta ${v['saldo_restante']:.2f}",
                                            size=11,
                                            weight=ft.FontWeight.BOLD,
                                            color=color_txt,
                                        ),
                                    ),
                                ],
                            ),
                            *items_ui,
                            ft.Divider(height=1),
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text(
                                        f"Total: ${v['total_venta']:.2f}  •  Abonado: ${v['total_abonado']:.2f}",
                                        size=11,
                                        color=ft.Colors.GREY_700,
                                    ),
                                    *btn_abonar,
                                ],
                            ),
                            *abonos_ui,
                        ],
                    ),
                )
            )

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(nombre),
                content=ft.Container(
                    width=380,
                    height=440,
                    content=ft.Column(
                        scroll=ft.ScrollMode.AUTO,
                        spacing=8,
                        controls=bloques if bloques else [ft.Text("Sin compras registradas.")],
                    ),
                ),
                actions=[
                    ft.FilledButton("Cerrar", on_click=lambda e: page.pop_dialog()),
                ],
            )
        )

    # --- Tarjetas agrupadas por clienta ---
    def crear_tarjeta_grupo(g: dict) -> ft.Control:
        debe = g["saldo_restante"] > 0
        color_bg = ft.Colors.ORANGE_50 if debe else ft.Colors.GREEN_50
        color_txt = ft.Colors.ORANGE_900 if debe else ft.Colors.GREEN_800
        etiqueta = f"Resta ${g['saldo_restante']:.2f}" if debe else "Pagada"
        num_compras = f"{g['num_ventas']} compra{'s' if g['num_ventas'] != 1 else ''}"

        acciones = []
        if debe and g["clienta_id"] and g["primera_pendiente"]:
            acciones.append(
                ft.FilledButton(
                    "+ Abono",
                    on_click=lambda e, venta=g["primera_pendiente"], n=g["clienta_nombre"]: abrir_modal_abono(venta, n),
                )
            )

        return ft.Card(
            content=ft.Container(
                padding=12,
                ink=True,
                on_click=lambda e, grp=g: abrir_detalle_clienta(grp),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            expand=True,
                            spacing=3,
                            controls=[
                                ft.Text(g["clienta_nombre"], size=15, weight=ft.FontWeight.BOLD),
                                ft.Text(
                                    f"{num_compras}  •  Total: ${g['total_venta']:.2f}  •  Abonado: ${g['total_abonado']:.2f}",
                                    size=12,
                                    color=ft.Colors.GREY_700,
                                ),
                                ft.Row(
                                    spacing=8,
                                    controls=[
                                        ft.Container(
                                            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                            border_radius=8,
                                            bgcolor=color_bg,
                                            content=ft.Text(etiqueta, size=11, weight=ft.FontWeight.BOLD, color=color_txt),
                                        ),
                                        ft.Text("Toca para ver detalle", size=11, color=ft.Colors.BLUE_700),
                                    ],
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
            page.update()
            return

        # Agrupar ventas por clienta
        grupos: dict[str, dict] = {}
        for v in ventas:
            key = v["clienta_id"] or "mostrador"
            if key not in grupos:
                grupos[key] = {
                    "clienta_id": v["clienta_id"],
                    "clienta_nombre": (v["clienta_nombre"] or "Venta mostrador").strip(),
                    "total_venta": 0.0,
                    "total_abonado": 0.0,
                    "saldo_restante": 0.0,
                    "num_ventas": 0,
                    "primera_pendiente": None,
                }
            g = grupos[key]
            g["total_venta"] += v["total_venta"]
            g["total_abonado"] += v["total_abonado"]
            g["saldo_restante"] += v["saldo_restante"]
            g["num_ventas"] += 1
            if v["estado"] == "pendiente" and g["primera_pendiente"] is None:
                g["primera_pendiente"] = v

        for g in grupos.values():
            lista_ventas.controls.append(crear_tarjeta_grupo(g))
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