"""Расширенный журнал полета с состоянием аппарата и записью касания."""
if __package__:
    from .polet_gelios import main
else:
    from polet_gelios import main


if __name__ == "__main__":
    main(checked=True)
