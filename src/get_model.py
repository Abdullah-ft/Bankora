"""Downloads the model of the search: multilingual-e5-small (MIT licence) as ONNX with 16-bit numbers, so that the server does not need torch.

    python src/get_model.py        # about 250 MB, once. The build on Vercel runs it too, and the server runs it if the files are missing

The version is fixed, and a file with another checksum is refused. Only the standard library is used."""
import hashlib
import sys
import urllib.request
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "model"
SOURCE = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78"
FILES = {
    "model_fp16.onnx": (f"{SOURCE}/onnx/model_fp16.onnx", "0e0fe349c99ea21c6f3aa273af21f7fb753c1e1174ef1647032029c2be3251c3"),
    "tokenizer.json": (f"{SOURCE}/tokenizer.json", "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
}


def fetch(files=FILES, folder=FOLDER):
    """The folder with the files. Only those that are missing are downloaded."""
    folder.mkdir(exist_ok=True)
    for name, (url, checksum) in files.items():
        if (folder / name).exists():
            continue
        print(f"Downloading {name} ...", file=sys.stderr, flush=True)
        part, seen = folder / f"{name}.part", hashlib.sha256()
        with urllib.request.urlopen(url, timeout=60) as answer, part.open("wb") as file:
            while block := answer.read(1 << 20):
                seen.update(block)
                file.write(block)
        if seen.hexdigest() != checksum:
            part.unlink()
            raise SystemExit(f"{name} is not the file that was tested. It was not saved.")
        part.replace(folder / name)
    return folder


if __name__ == "__main__":
    print(f"The model is in {fetch()}")
