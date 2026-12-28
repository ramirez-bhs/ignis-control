import flet as ft
from database.database import init_db
from controladores.updater import verificar_y_avisar
from vistas.stock_view import build_stock_view
from vistas.clientas_view import build_clientas_view
from vistas.ventas_view import build_ventas_view
from vistas.resumen_view import build_resumen_view

def main(page: ft.Page):
    init_db()  # Crea ignis_control.db automáticamente al abrir

    page.title = "Ignis Control"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0

    # Ajuste superior inteligente: amplio en celular (barra/notch), compacto en PC/Web
    es_movil = page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)
    contenido = ft.Container(
        expand=True,
        padding=ft.Padding(left=16, right=16, top=44 if es_movil else 16, bottom=8),
    )

    def cambiar_vista(indice: int):
        if indice == 0:
                    contenido.content = build_resumen_view(page)
        elif indice == 1:
            contenido.content = build_ventas_view(page)
        elif indice == 2:
            contenido.content = build_clientas_view(page)
        elif indice == 3:
            contenido.content = build_stock_view(page)
        
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        on_change=lambda e: cambiar_vista(e.control.selected_index),
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART_OUTLINED, selected_icon=ft.Icons.BAR_CHART, label="Resumen"),
            ft.NavigationBarDestination(icon=ft.Icons.POINT_OF_SALE_OUTLINED, selected_icon=ft.Icons.POINT_OF_SALE, label="Vender"),
            ft.NavigationBarDestination(icon=ft.Icons.PEOPLE_OUTLINE, selected_icon=ft.Icons.PEOPLE, label="Clientas"),
            ft.NavigationBarDestination(icon=ft.Icons.INVENTORY_2_OUTLINED, selected_icon=ft.Icons.INVENTORY_2, label="Stock"),            
        ],
    )

    page.add(contenido)
    cambiar_vista(0)
    verificar_y_avisar(page)

ft.run(main)