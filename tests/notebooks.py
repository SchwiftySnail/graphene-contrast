from pathlib import Path
import nbformat
from nbclient import NotebookClient

for file in sorted(Path("notebooks").glob("*.ipynb")):
    book = nbformat.read(file, as_version=4)
    nbformat.validate(book)
    NotebookClient(book, timeout=160, kernel_name="python3").execute()
    print(file, "passed")
