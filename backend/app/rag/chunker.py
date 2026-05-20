import re


class DocumentChunker:
    """
    Requirement-aware chunker.

    WHY:
    Validation traceability systems should chunk by requirement,
    not by raw character count.

    RESULT:
    1 requirement = 1 semantic chunk
    """

    def __init__(self):
        pass

    def chunk_text(self, text):
        """
        Convert document text into requirement-aware chunks.
        """

        chunks = []

        # Split line-by-line
        lines = text.splitlines()

        current_chunk = []

        for line in lines:
            line = line.strip()

            if not line:
                continue

            # Detect requirement/table rows
            if self._is_requirement_start(line):

                # Save previous chunk
                if current_chunk:
                    chunks.append("\n".join(current_chunk).strip())

                current_chunk = [line]

            else:
                current_chunk.append(line)

        # Final chunk
        if current_chunk:
            chunks.append("\n".join(current_chunk).strip())

        return [
            chunk
            for chunk in chunks
            if self._is_meaningful_chunk(chunk)
        ]

    def _is_requirement_start(self, line):
        """
        Detect lifecycle requirement rows.
        """

        patterns = [
            r"^(URS|FRS|DS|IQ|OQ|PQ)-\d+",
            r"^(URS|FRS|DS|IQ|OQ|PQ)\s+ID",
        ]

        return any(re.search(pattern, line, re.IGNORECASE) for pattern in patterns)

    def _is_meaningful_chunk(self, chunk):
        """
        Remove useless chunks.
        """

        junk_patterns = [
            "approval section",
            "prepared by",
            "reviewed by",
            "approved by",
            "signature",
            "compliance and use note",
            "draft for testing",
        ]

        chunk_lower = chunk.lower()

        return not any(pattern in chunk_lower for pattern in junk_patterns)
