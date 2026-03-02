#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Semplice tester OPC UA da terminale.

- Permette di testare la connessione a uno o più endpoint OPC UA.
- Modalità:
    * Con argomento --endpoint: testa direttamente quell'endpoint.
    * Senza argomenti: avvia una modalità interattiva con menu.

Uso rapido:
    python opcua_tester.py --endpoint opc.tcp://192.168.2.10:4840
    python opcua_tester.py
"""

import sys
import socket
import argparse
from urllib.parse import urlparse

try:
    from opcua import Client
except ImportError:
    print("Errore: modulo 'opcua' non trovato.\n"
          "Installa prima la libreria con:\n"
          "    pip install opcua")
    sys.exit(1)


def normalize_endpoint(ep: str) -> str:
    """
    Normalizza l'endpoint:
    - se manca lo schema, aggiunge opc.tcp://
    - se manca la porta, lascia gestire al server (default 4840 di solito)
    """
    ep = ep.strip()
    if not ep:
        raise ValueError("Endpoint vuoto")

    if not ep.startswith("opc.tcp://"):
        ep = "opc.tcp://" + ep

    return ep


def extract_host_port(endpoint: str) -> tuple[str, int]:
    """
    Estrae host e porta dall'endpoint opc.tcp://host:port
    Se la porta non è presente, usa 4840.
    """
    parsed = urlparse(endpoint)
    host = parsed.hostname
    port = parsed.port or 4840

    if host is None:
        raise ValueError(f"Impossibile estrarre host da endpoint: {endpoint}")

    return host, port


def test_tcp(endpoint: str, timeout: float = 3.0) -> tuple[bool, str]:
    """
    Test grezzo TCP: verifica se la porta dell'endpoint è raggiungibile.
    """
    try:
        host, port = extract_host_port(endpoint)
        with socket.create_connection((host, port), timeout=timeout):
            return True, f"TCP OK → {host}:{port} raggiungibile"
    except Exception as e:
        return False, f"TCP FAIL → {e}"


def test_opcua(endpoint: str, timeout: float = 5.0) -> tuple[bool, str]:
    """
    Testa una connessione OPC UA:
    - tenta la connect
    - prova a leggere il RootFolder
    """
    endpoint = normalize_endpoint(endpoint)

    # Primo test: TCP
    tcp_ok, tcp_msg = test_tcp(endpoint, timeout=timeout)
    print("   " + tcp_msg)
    if not tcp_ok:
        return False, "Connessione OPC UA impossibile perché la porta non è raggiungibile."

    client = Client(endpoint)
    client.application_uri = "urn:python-opcuatest:client"

    # Connessione anonima, nessuna security (per test)
    client.set_user("")  # anonimo

    try:
        client.session_timeout = int(timeout * 1000)
        client.connect()
        # Se arrivo qui, la sessione è attiva. Provo a leggere il RootFolder.
        root = client.get_root_node()
        children = root.get_children()
        return True, f"OPC UA OK → sessione stabilita, RootFolder ha {len(children)} nodi figli."
    except Exception as e:
        return False, f"OPC UA FAIL → {e}"
    finally:
        try:
            client.disconnect()
        except Exception:
            pass


def print_result(endpoint: str, ok: bool, message: str) -> None:
    status = "[OK ]" if ok else "[FAIL]"
    print(f"{status} Endpoint: {endpoint}")
    print(f"      {message}\n")


def interactive_menu() -> None:
    """
    Modalità interattiva con un piccolo menu testuale.
    """
    endpoints: list[str] = []

    print("=== OPC UA Tester Interattivo ===")
    print("Suggerimento: il formato classico è 192.168.2.10:4840 oppure opc.tcp://192.168.2.10:4840\n")

    while True:
        print("Menu:")
        print("  1) Aggiungi endpoint")
        print("  2) Elenca endpoint")
        print("  3) Testa un endpoint")
        print("  4) Testa tutti gli endpoint")
        print("  q) Esci")
        choice = input("Seleziona un'opzione: ").strip().lower()

        if choice == "1":
            ep = input("Inserisci endpoint (es. 192.168.2.10:4840): ").strip()
            if not ep:
                print("Endpoint vuoto, annullato.\n")
                continue
            try:
                ep_norm = normalize_endpoint(ep)
                endpoints.append(ep_norm)
                print(f"Aggiunto: {ep_norm}\n")
            except Exception as e:
                print(f"Errore endpoint: {e}\n")

        elif choice == "2":
            if not endpoints:
                print("Nessun endpoint inserito.\n")
            else:
                print("Endpoint configurati:")
                for i, ep in enumerate(endpoints, start=1):
                    print(f"  {i}) {ep}")
                print("")

        elif choice == "3":
            if not endpoints:
                print("Nessun endpoint, aggiungine almeno uno prima.\n")
                continue
            print("Seleziona l'endpoint da testare:")
            for i, ep in enumerate(endpoints, start=1):
                print(f"  {i}) {ep}")
            try:
                idx = int(input("Numero: ").strip())
                if not (1 <= idx <= len(endpoints)):
                    print("Indice non valido.\n")
                    continue
            except ValueError:
                print("Input non valido.\n")
                continue
            ep = endpoints[idx - 1]
            print(f"\nTest connessione a: {ep}")
            ok, msg = test_opcua(ep)
            print_result(ep, ok, msg)

        elif choice == "4":
            if not endpoints:
                print("Nessun endpoint, aggiungine almeno uno prima.\n")
                continue
            for ep in endpoints:
                print(f"\nTest connessione a: {ep}")
                ok, msg = test_opcua(ep)
                print_result(ep, ok, msg)

        elif choice == "q":
            print("Uscita.")
            break

        else:
            print("Opzione non riconosciuta.\n")


def parse_args():
    parser = argparse.ArgumentParser(description="Tester di connessione OPC UA.")
    parser.add_argument(
        "-e", "--endpoint",
        action="append",
        help="Endpoint OPC UA da testare (puoi specificarlo più volte). "
             "Esempio: opc.tcp://192.168.2.10:4840 oppure 192.168.2.10:4840",
    )
    parser.add_argument(
        "-t", "--timeout",
        type=float,
        default=5.0,
        help="Timeout in secondi per il test (default: 5.0)."
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Se nessun endpoint passato, entra in modalità interattiva
    if not args.endpoint:
        interactive_menu()
        return

    # Modalità non interattiva: testa tutti gli endpoint passati da riga di comando
    for raw_ep in args.endpoint:
        try:
            ep = normalize_endpoint(raw_ep)
        except Exception as e:
            print_result(raw_ep, False, f"Endpoint non valido: {e}")
            continue

        print(f"\nTest connessione a: {ep}")
        ok, msg = test_opcua(ep, timeout=args.timeout)
        print_result(ep, ok, msg)


if __name__ == "__main__":
    main()