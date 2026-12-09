
import re
import sys
import time
import socket
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from tkinter import Tk, filedialog


class KRNLInterpreter:
    VERSION = "1.9"
    CHUNK_SIZE = 64 * 1024
    MAX_SIZE = 1024 * 1024 * 1024

    def __init__(self):
        self.ready = False
        self.selected_url = None
        self.download_mode = "file"
        self.base_dir = Path(__file__).resolve().parent

    def log(self, message):
        print(f"[KRNL] {message}", flush=True)

    def validate_url(self, url):
        parsed = urllib.parse.urlparse(url)

        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("Invalid HTTPS URL.")

        return parsed

    def select_link(self, default_url):
        print("\n[C] Custom URL")
        print("[Y] Default URL")
        print("[H] HTML Download")

        choice = input("Select C/Y/H: ").strip().upper()

        if choice == "C":
            url = input("Enter URL: ").strip()
            self.download_mode = "file"

        elif choice == "Y":
            url = default_url
            self.download_mode = "file"

        elif choice == "H":
            url = input("Enter HTML URL: ").strip()
            self.download_mode = "html"

        else:
            raise ValueError("Enter C, Y or H.")

        self.validate_url(url)

        self.selected_url = url

        if self.download_mode == "html":
            self.log("HTML download mode selected.")
        else:
            self.log("Link selected.")

    def choose_folder(self):
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        try:
            folder = filedialog.askdirectory(
                title="Choose download folder"
            )
        finally:
            root.destroy()

        if not folder:
            raise RuntimeError("Folder selection cancelled.")

        return Path(folder)

    def get_destination(self, target, filename):
        if not target or not target.strip():
            folder = self.choose_folder()
        else:
            match = re.fullmatch(
                r"""(["'])(.*?)\1""",
                target.strip()
            )

            if not match:
                raise SyntaxError("Invalid O>> folder.")

            folder = Path(match.group(2)).expanduser()

        folder.mkdir(parents=True, exist_ok=True)

        return folder / filename

    def download(self, url, target):
        if not url:
            raise RuntimeError("No URL selected.")

        parsed = self.validate_url(url)

        raw_filename = Path(
            urllib.parse.unquote(parsed.path)
        ).name

        if self.download_mode == "html":
            if raw_filename:
                filename = Path(raw_filename).stem + ".html"
            else:
                filename = "index.html"

        else:
            filename = raw_filename

            if not filename:
                raise ValueError("Filename not found in URL.")

        destination = self.get_destination(
            target,
            filename
        )

        temporary = destination.with_name(
            destination.name + ".part"
        )

        if destination.exists() or temporary.exists():
            raise FileExistsError(
                "Destination or temporary file already exists."
            )

        self.log("Connecting to download server...")

        if self.download_mode == "html":
            self.log("Downloading HTML page...")

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "KRNL-Downloader/1.9"
            }
        )

        downloaded = 0
        started = time.monotonic()
        last_display = 0

        try:
            with urllib.request.urlopen(
                request,
                timeout=15
            ) as response:

                if response.status != 200:
                    raise RuntimeError(
                        f"HTTP {response.status}"
                    )

                header = response.headers.get(
                    "Content-Length"
                )

                total = int(header) if header else 0

                if total > self.MAX_SIZE:
                    raise RuntimeError(
                        "File exceeds 1 GB."
                    )

                if total:
                    self.log(
                        f"File size: {total / 1048576:.2f} MB"
                    )
                else:
                    self.log(
                        "Server did not provide file size."
                    )

                with open(temporary, "xb") as output:

                    while True:
                        try:
                            chunk = response.read(
                                self.CHUNK_SIZE
                            )

                        except (
                            TimeoutError,
                            socket.timeout,
                            ConnectionError,
                            OSError
                        ) as error:
                            raise RuntimeError(
                                "Not Internet [695]"
                            ) from error

                        if not chunk:
                            break

                        downloaded += len(chunk)

                        if downloaded > self.MAX_SIZE:
                            raise RuntimeError(
                                "File exceeds 1 GB."
                            )

                        output.write(chunk)

                        now = time.monotonic()
                        elapsed = max(
                            now - started,
                            0.001
                        )

                        speed = (
                            downloaded / elapsed / 1048576
                        )

                        mb = downloaded / 1048576

                        if total:
                            percent = min(
                                downloaded / total * 100,
                                100
                            )

                            remaining = max(
                                total - downloaded,
                                0
                            ) / 1048576

                            display = (
                                f"\r[KRNL] {percent:6.2f}% | "
                                f"{mb:.2f}/"
                                f"{total / 1048576:.2f} MB | "
                                f"{speed:.2f} MB/s | "
                                f"Remaining: "
                                f"{remaining:.2f} MB"
                            )

                        else:
                            display = (
                                f"\r[KRNL] ?% | "
                                f"{mb:.2f} MB | "
                                f"{speed:.2f} MB/s | "
                                f"Total unknown"
                            )

                        if now - last_display >= 0.1:
                            print(
                                display,
                                end="",
                                flush=True
                            )

                            last_display = now

            if total and downloaded != total:
                raise RuntimeError(
                    "Not Internet [695]"
                )

            if downloaded == 0:
                raise RuntimeError(
                    "Downloaded file is empty."
                )

            temporary.replace(destination)

            print()

            self.log("100.00% | Download completed.")
            self.log(f"Saved: {destination}")

            if self.download_mode == "html":
                self.log("HTML file saved successfully.")

            self.log("Downloaded file was not executed.")

        except urllib.error.URLError as error:
            if temporary.exists():
                temporary.unlink()

            raise RuntimeError(
                "Not Internet [695]"
            ) from error

        except Exception:
            if temporary.exists():
                temporary.unlink()

            raise

    def execute(self, line):
        line = line.strip()

        if not line or line.startswith("#"):
            return

        if line == "import krnl as setup":
            self.log("Module loaded.")
            return

        if line.startswith("setup.crl.skip.krnl:"):
            self.log("Configuration loaded.")
            return

        if line.startswith("krnl.setup("):
            self.log("Setup initialized.")
            return

        if line == "krnl.prepare_download":
            self.ready = True
            self.log("Download prepared.")
            return

        if line == "krnl.open(internet_download)":
            if not self.ready:
                raise RuntimeError(
                    "Download not prepared."
                )

            self.log("Internet download opened.")
            return

        if line.startswith("krnl.link.select"):
            match = re.fullmatch(
                r"""krnl\.link\.select\(\s*(["'])(.*?)\1\s*\)""",
                line
            )

            if not match:
                raise SyntaxError(
                    "Invalid link selection syntax."
                )

            self.select_link(match.group(2))
            return

        if line.startswith("krnl.internet.download("):
            if not self.ready:
                raise RuntimeError(
                    "Download not prepared."
                )

            match = re.fullmatch(
                r"""krnl\.internet\.download\(\s*(.*?)\s*\)\s*(?:O>>\s*(.*))?""",
                line
            )

            if not match:
                raise SyntaxError(
                    "Invalid download syntax."
                )

            expression = match.group(1).strip()
            target = match.group(2)

            if expression == "krnl.link":
                url = self.selected_url

            else:
                url_match = re.fullmatch(
                    r"""(["'])(.*?)\1""",
                    expression
                )

                if not url_match:
                    raise SyntaxError("Invalid URL.")

                url = url_match.group(2)

            self.download(url, target)
            return

        if line == "krnl.download.exit":
            self.ready = False
            self.log("Download session closed.")
            return

        raise SyntaxError(
            f"Unknown command: {line}"
        )

    def run(self):
        source = self.base_dir / "main.krnl"

        if not source.is_file():
            print(
                f"[KRNL ERROR] main.krnl not found: {source}"
            )
            return 1

        self.log(f"Interpreter {self.VERSION}")
        self.log("Running main.krnl")

        try:
            lines = source.read_text(
                encoding="utf-8-sig"
            ).splitlines()

            for number, line in enumerate(
                lines,
                start=1
            ):

                try:
                    self.execute(line)

                except Exception as error:

                    if "Not Internet [695]" in str(error):
                        print(
                            "\n[KRNL ERROR] Not Internet [695]"
                        )

                        print(
                            "[KRNL] Download stopped."
                        )

                    else:
                        print(
                            f"\n[KRNL ERROR] Line "
                            f"{number}: {error}"
                        )

                    return 1

            self.log("Program finished.")
            return 0

        except Exception as error:
            print(f"[KRNL ERROR] {error}")
            return 1


if __name__ == "__main__":

    try:
        interpreter = KRNLInterpreter()
        result = interpreter.run()

        print(
            f"\n[KRNL] Exit code: {result}"
        )

    except KeyboardInterrupt:
        print(
            "\n[KRNL] Operation cancelled."
        )

    except Exception as error:
        print(
            f"\n[KRNL FATAL ERROR] {error}"
        )

    input("\nPress ENTER to close...")
