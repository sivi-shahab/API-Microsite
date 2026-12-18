"""Ambil gambar KTP/NPWP satu tiket langsung dari DMS untuk ditampilkan (tanpa OCR, tanpa disimpan)."""
from dataclasses import dataclass

from .dms_client import DmsClient
from .documents import DmsDocument, DocumentType
from .images import detect_image_type


class DocumentNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class DocumentImage:
    document: DmsDocument
    content: bytes
    # Ditentukan dari isi file, bukan dari header DMS.
    content_type: str
    extension: str
    # Jumlah dokumen jenis ini di tiket.
    total: int


class DocumentViewer:
    def __init__(self, dms: DmsClient):
        self._dms = dms

    def show(self, ticket_id: str, doc_type: DocumentType, index: int = 1) -> DocumentImage:
        """Dokumen ke-`index` (1 = terbaru) berjenis `doc_type`.

        Raise `DocumentNotFoundError` bila tidak ada, `UnsupportedImageError` bila isinya bukan gambar;
        error search/download DMS diteruskan apa adanya.
        """
        documents = sorted(
            (document for document in self._dms.search_by_ticket(ticket_id) if document.type is doc_type),
            key=lambda document: document.created_at,
            reverse=True,
        )
        if not 1 <= index <= len(documents):
            raise DocumentNotFoundError(
                f"Dokumen {doc_type.value} ke-{index} tidak ada di tiket {ticket_id} (tersedia {len(documents)})"
            )

        document = documents[index - 1]
        content = self._dms.download(document.node_id).content
        content_type, extension = detect_image_type(content)
        return DocumentImage(document, content, content_type, extension, total=len(documents))
