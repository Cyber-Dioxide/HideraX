import os
import json
import hashlib
from decimal import Decimal

import requests
import qrcode
from bip_utils import Bip39MnemonicEncoder, Ed25519Blake2bPrivateKey, NanoAddrEncoder
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

console = Console()

WALLET_DIR = "wallet_XNO"
WALLET_NAME = "CyOX2_XNO"
INFO_PATH = os.path.join(WALLET_DIR, "wallet_info.json")
# Public Nano node, used read-only for the balance.
RPC_URL = "https://rainstorm.city/api"
RAW_PER_XNO = Decimal(10) ** 30


def wallet_exists():
    return os.path.exists(INFO_PATH)


def derive_account(seed, index=0):
    """Nano's own derivation, the one Natrium, Nautilus and Nault use for a 64-hex seed
    or its 24 words: private key = blake2b(seed + index as 4 bytes big-endian, 32 bytes),
    public key = ed25519 with blake2b, address = nano_ + base32(key) + checksum."""
    private_key = hashlib.blake2b(seed + index.to_bytes(4, "big"), digest_size=32).digest()
    public_key = Ed25519Blake2bPrivateKey.FromBytes(private_key).PublicKey()
    return private_key, NanoAddrEncoder.EncodeKey(public_key)


def create_wallet():
    if wallet_exists():
        console.print("[yellow]⚠️ Wallet already exists.[/yellow]\n")
        return

    os.makedirs(WALLET_DIR, exist_ok=True)

    seed = os.urandom(32)
    private_key, address = derive_account(seed)

    wallet_info = {
        "address": address,
        "seed": seed.hex().upper(),
        # The same 32-byte seed written as 24 BIP39 words.
        "mnemonic": str(Bip39MnemonicEncoder().Encode(seed)),
        "private_key": private_key.hex().upper(),
    }

    with open(INFO_PATH, "w") as f:
        json.dump(wallet_info, f, indent=4)

    console.print(Panel.fit(f"[green]✅ XNO Wallet Created![/green]\n"
                            f"[bold cyan]Address:[/bold cyan] {address}\n"
                            f"[bold cyan]Seed:[/bold cyan] {wallet_info['seed']}\n"
                            f"[bold cyan]Mnemonic:[/bold cyan] {wallet_info['mnemonic']}\n"
                            f"[bold cyan]Private Key:[/bold cyan] {wallet_info['private_key']}",
                            title="New Nano Wallet"))


def load_wallet():
    if not wallet_exists():
        return None
    with open(INFO_PATH, "r") as f:
        return json.load(f)


def get_xno_balance(address):
    """Return (balance, receivable) in XNO, or None when the node cannot be reached."""
    try:
        res = requests.post(RPC_URL, json={"action": "account_balance", "account": address}, timeout=15)
        data = res.json()
        balance = Decimal(data["balance"]) / RAW_PER_XNO
        receivable = Decimal(data.get("receivable", data.get("pending", "0"))) / RAW_PER_XNO
        return balance, receivable
    except Exception:
        return None


def view_wallet():
    wallet = load_wallet()
    if not wallet:
        console.print("[red]❌ Wallet not found.[/red]\n")
        return

    result = get_xno_balance(wallet["address"])
    if result is None:
        balance_line = "[yellow]Could not reach the Nano node[/yellow]"
    else:
        balance, receivable = result
        balance_line = f"{balance.normalize():f} XNO"
        if receivable > 0:
            balance_line += (f" (+ {receivable.normalize():f} XNO receivable: open the seed in a Nano "
                             f"wallet such as Natrium or Nautilus to receive it)")

    console.print(Panel.fit(f"[bold cyan]Address:[/bold cyan] {wallet['address']}\n"
                            f"[bold cyan]Balance:[/bold cyan] {balance_line}\n"
                            f"[bold cyan]Seed:[/bold cyan] {wallet['seed']}\n"
                            f"[bold cyan]Mnemonic:[/bold cyan] {wallet['mnemonic']}\n"
                            f"[bold cyan]Private Key:[/bold cyan] {wallet['private_key']}",
                            title="[green]Nano Wallet Info[/green]"))


def receive_xno():
    wallet = load_wallet()
    if not wallet:
        console.print("[red]❌ Wallet not found.[/red]\n")
        return

    address = wallet["address"]
    table = Table(title="📥 Receive XNO", header_style="bold magenta")
    table.add_column("Network", style="cyan")
    table.add_column("Address", style="green")
    table.add_row("Nano Mainnet", address)
    console.print(table)

    console.print("[bold green]Scan this QR to receive XNO:[/bold green]")
    qr = qrcode.QRCode(border=1)
    qr.add_data("nano:" + address)
    qr.make(fit=True)
    qr.print_ascii(invert=True)


def main_menu():
    while True:
        console.print(Panel("[bold yellow]Welcome to your XNO Wallet CLI[/bold yellow]",
                            subtitle="🔐 [green]Secure • Local • Feeless[/green]", expand=False))

        if wallet_exists():
            console.print("[bold blue]1.[/bold blue] View Wallet")
        else:
            console.print("[bold blue]1.[/bold blue] Create Wallet")

        console.print("[bold blue]2.[/bold blue] Receive XNO")
        console.print("[bold blue]3.[/bold blue] Exit")

        choice = Prompt.ask("\n[bold green]Select an option[/bold green]", choices=["1", "2", "3"])

        if choice == "1":
            if wallet_exists():
                view_wallet()
            else:
                create_wallet()
        elif choice == "2":
            receive_xno()
        elif choice == "3":
            console.print("[bold red]Goodbye![/bold red]")
            break


if __name__ == "__main__":
    main_menu()
