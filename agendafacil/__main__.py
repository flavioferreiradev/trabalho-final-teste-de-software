import argparse
import logging

from waitress import create_server

from . import criar_app


def main():
    parser = argparse.ArgumentParser(description="API REST do AgendaFácil")
    parser.add_argument("--banco", default="dados/agendafacil.sqlite3")
    parser.add_argument("--porta", type=int, default=8000)
    args = parser.parse_args()

    logging.getLogger("waitress.queue").setLevel(logging.ERROR)
    servidor = create_server(
        criar_app(args.banco), host="127.0.0.1", port=args.porta, threads=8
    )
    print(f"AgendaFácil disponível em http://127.0.0.1:{servidor.effective_port}", flush=True)
    servidor.run()


if __name__ == "__main__":
    main()
