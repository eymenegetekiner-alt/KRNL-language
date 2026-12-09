
import re
import time
import urllib.request
import urllib.error
from pathlib import Path
from tkinter import Tk, filedialog
from urllib.parse import urlparse

VERSION = "2.0"
CHUNK_SIZE = 1024
DEFAULT_URL = "https://raw.githubusercontent.com/eymenegetekiner-alt/paint-studio/main/PS-setup-setupping-files.exe"


class KRNLInterpreter:
    def __init__(self):
        self.base = Path(__file__).resolve().parent
        self.selected_url = None
        self.mode = None
        self.output_dir = None
        self.speed_limit = None

    def log(self, message):
        print("[KRNL] " + message)

    def error(self, message):
        print("[KRNL ERROR] " + message)

    def choose_folder(self):
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        folder = filedialog.askdirectory(title="KRNL - Select download folder")
        root.destroy()
        return Path(folder) if folder else None

    def speedlimit(self, line):
        pattern = r"krnl\.speedlimit\(\s*(\d+)\s*\)\s*\(\s*KB\s*\)\s*\(\s*S\s*\)"
        match = re.fullmatch(pattern, line, re.IGNORECASE)

        if not match:
            self.error("Invalid speedlimit syntax.")
            return

        amount = int(match.group(1))
        if amount <= 0:
            self.error("Speed limit must be greater than zero.")
            return

        self.speed_limit = amount * 1024
        self.log(f"HTML speed limit: {amount} KB/s")

    def select_link(self, line):
        match = re.search(
            r'krnl\.link\.select\(\s*"([^"]+)"\s*\)',
            line
        )

        if not match:
            self.error("Invalid link selection command.")
            return

        default_url = match.group(1)

        print()
        print("[C] Custom URL")
        print("[Y] Default URL")
        print("[H] HTML Download")

        choice = input("Select C/Y/H: ").strip().upper()

        if choice == "C":
            self.selected_url = input("Enter custom URL: ").strip()
            self.mode = "C"

        elif choice == "Y":
            self.selected_url = default_url
            self.mode = "Y"

        elif choice == "H":
            self.selected_url = input("Enter HTML URL: ").strip()
            self.mode = "H"

        else:
            self.error("Invalid selection.")
            return

        if not self.selected_url.startswith(("http://", "https://")):
            self.error("Invalid URL.")
            self.selected_url = None
            return

        self.log("Internet download opened.")

    def set_output(self, line):
        match = re.search(r'O>>\s*"([^"]+)"', line)

        if match:
            self.output_dir = Path(match.group(1)).expanduser()
        elif "O>>" in line:
            self.output_dir = self.choose_folder()

        if self.output_dir:
            self.log(f"Output folder: {self.output_dir}")

    def download(self):
        if not self.selected_url:
            self.error("No URL selected.")
            return

        if self.output_dir is None:
            self.output_dir = self.choose_folder()

        if self.output_dir is None:
            self.error("No output folder selected.")
            return

        self.output_dir.mkdir(parents=True, exist_ok=True)

        request = urllib.request.Request(
            self.selected_url,
            headers={"User-Agent": "KRNL-Interpreter/2.0"}
        )

        try:
            self.log("Connecting to download server...")

            with urllib.request.urlopen(request, timeout=30) as response:
                total_header = response.headers.get("Content-Length")
                total = int(total_header) if total_header else None

                if self.mode == "H":
                    filename = "index.html"
                    self.log("HTML download mode selected.")
                    self.log("Downloading HTML page...")
                else:
                    filename = Path(urlparse(self.selected_url).path).name
                    if not filename:
                        filename = "download.bin"
                    self.log("Downloading file...")

                destination = self.output_dir / filename
                temporary = destination.with_name(destination.name + ".part")

                if total is None:
                    self.log("Server did not provide file size.")

                downloaded = 0
                start = time.monotonic()
                last_report = start

                try:
                    with open(temporary, "wb") as file:
                        while True:
                            chunk = response.read(CHUNK_SIZE)
                            if not chunk:
                                break

                            file.write(chunk)
                            downloaded += len(chunk)

                            # Speed limit is exclusive to HTML mode.
                            if self.mode == "H" and self.speed_limit:
                                expected_time = downloaded / self.speed_limit
                                elapsed = time.monotonic() - start

                                if expected_time > elapsed:
                                    time.sleep(expected_time - elapsed)

                            now = time.monotonic()

                            if now - last_report >= 0.5:
                                elapsed = max(now - start, 0.001)
                                speed = downloaded / elapsed / 1024

                                if total:
                                    percent = downloaded / total * 100
                                    remaining = max(total - downloaded, 0)

                                    print(
                                        f"\r[KRNL] {percent:.2f}% | "
                                        f"{downloaded / 1048576:.2f} MB | "
                                        f"{speed:.2f} KB/s | "
                                        f"{remaining / 1048576:.2f} MB left",
                                        end="",
                                        flush=True
                                    )
                                else:
                                    print(
                                        f"\r[KRNL] ?% | "
                                        f"{downloaded / 1048576:.2f} MB | "
                                        f"{speed:.2f} KB/s | Total unknown",
                                        end="",
                                        flush=True
                                    )

                                last_report = now

                    print()
                    temporary.replace(destination)

                    self.log("100.00% | Download completed.")
                    self.log(f"Saved: {destination}")
                    self.log("HTML file saved successfully." if self.mode == "H"
                             else "Download saved successfully.")
                    self.log("Downloaded file was not executed.")

                except Exception:
                    if temporary.exists():
                        temporary.unlink()
                    raise

        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            self.error("Not Internet [695]")
            self.log("Download stopped.")
            self.log(str(exc))

        finally:
            self.selected_url = None
            self.mode = None

    def run(self):
        print(f"[KRNL] Interpreter {VERSION}")
        self.log("Running main.krnl")

        source = self.base / "main.krnl"

        if not source.exists():
            self.error("main.krnl not found.")
            return

        self.log("Module loaded.")
        self.log("Configuration loaded.")
        self.log("Setup initialized.")
        self.log("Download prepared.")

        for line_number, raw in enumerate(
            source.read_text(encoding="utf-8").splitlines(), 1
        ):
            line = raw.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith("krnl.speedlimit"):
                self.speedlimit(line)

            elif line.startswith("krnl.link.select"):
                self.select_link(line)

            elif line.startswith("O>>"):
                self.set_output(line)

            elif line == "krnl.download.html":
                if self.mode != "H":
                    self.error(f"Line {line_number}: HTML mode not selected.")
                else:
                    self.download()

            elif line in ("krnl.download", "krnl.download.start"):
                self.download()

            elif line == "krnl.download.finish":
                self.log("Download session closed.")

            elif line in (
                "krnl.config.load",
                "krnl.setup.init",
                "krnl.download.prepare"
            ):
                continue

            else:
                self.error(f"Line {line_number}: Unknown command: {line}")

        self.log("Program finished.")
        print()
        print("[KRNL] Exit code: 0")


if __name__ == "__main__":
    try:
        KRNLInterpreter().run()
    except KeyboardInterrupt:
        print("\n[KRNL] Download interrupted.")
    except Exception as exc:
        print(f"\n[KRNL ERROR] {exc}")

    input("\nPress ENTER to close...")
