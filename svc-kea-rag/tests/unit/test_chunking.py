import unittest

from app.application.use_cases.chunking import split_into_chunks


class ChunkingTests(unittest.TestCase):
    def test_empty_or_blank_text_yields_no_chunks(self):
        self.assertEqual(split_into_chunks("", max_chars=100, overlap=10), [])
        self.assertEqual(split_into_chunks("   \n\t  ", max_chars=100, overlap=10), [])

    def test_short_text_is_a_single_chunk(self):
        self.assertEqual(
            split_into_chunks("Contrato de honorários.", max_chars=1200, overlap=150),
            ["Contrato de honorários."],
        )

    def test_long_text_is_split_within_limit_and_overlaps(self):
        words = [f"palavra{i}" for i in range(400)]
        text = " ".join(words)
        chunks = split_into_chunks(text, max_chars=200, overlap=30)

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 200)
        # Nenhuma palavra fica sem trecho.
        joined = " ".join(chunks)
        for word in words:
            self.assertIn(word, joined)

    def test_progress_is_guaranteed_without_separators(self):
        chunks = split_into_chunks("x" * 1000, max_chars=100, overlap=99)
        self.assertTrue(chunks)
        self.assertLessEqual(len(chunks), 1000)

    def test_invalid_overlap_is_rejected(self):
        with self.assertRaises(ValueError):
            split_into_chunks("texto", max_chars=10, overlap=10)


if __name__ == "__main__":
    unittest.main()
