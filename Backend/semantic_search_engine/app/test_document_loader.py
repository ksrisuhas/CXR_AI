from pathlib import Path

from document_loader import (
    load_document,
    SUPPORTED_EXTENSIONS
)


DATA_PATH = Path(__file__).resolve().parent.parent / "test_data"


def main():

    passed = 0
    failed = 0

    print("\nDOCUMENT EXTRACTION TEST")
    print("=" * 60)

    for extension in sorted(SUPPORTED_EXTENSIONS):

        file_path = DATA_PATH / f"sample{extension}"

        print(f"\nFile: {file_path.name}")
        print("-" * 60)

        try:
            text = load_document(file_path)

            print(f"Characters extracted: {len(text)}")
            print(f"Preview:\n{text[:300]}")
            print("Status: PASS")

            passed += 1

        except Exception as error:

            print(f"Error: {error}")
            print("Status: FAIL")

            failed += 1

    print("\n" + "=" * 60)
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()