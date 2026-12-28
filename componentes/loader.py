import flet as ft

def mostrar_cargando(page: ft.Page, mensaje: str = "Cargando..."):
    dialogo = ft.AlertDialog(
        modal=True,
        content=ft.Row(
            tight=True,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=16,
            controls=[
                ft.ProgressRing(width=28, height=28, stroke_width=3),
                ft.Text(mensaje, size=14, weight=ft.FontWeight.W_500),
            ],
        ),
    )
    page.show_dialog(dialogo)
    page.update()

def ocultar_cargando(page: ft.Page):
    page.pop_dialog()
    page.update()