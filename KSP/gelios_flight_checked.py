"""Дополнительные записи в журнале и прогноз времени входа в атмосферу."""
if __package__:
    from .gelios_flight import main
else:
    from gelios_flight import main


if __name__ == "__main__":
    main(checked=True)
