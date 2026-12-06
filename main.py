"""Точка входа для запуска приложения X Receipt Base."""

from ui.app import XReceiptBaseApp


def main() -> None:
    app = XReceiptBaseApp()
    app.mainloop()


if __name__ == "__main__":
    main()
