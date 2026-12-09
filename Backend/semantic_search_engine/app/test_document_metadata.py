from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

from document_metadata import (
    extract_metadata,
    calculate_file_hash
)


DATA_PATH = (
    Path(__file__).resolve().parent.parent / "test_data"
)


def main():

    print("\nDOCUMENT METADATA TEST")
    print("=" * 60)

    passed = 0
    failed = 0

    for extension in [".pdf", ".docx", ".txt", ".md"]:

        file_path = DATA_PATH / f"sample{extension}"

        print(f"\nFile: {file_path.name}")
        print("-" * 60)

        try:

            metadata = extract_metadata(file_path)

            for key, value in metadata.items():
                print(f"{key}: {value}")

            assert metadata["file_name"] == file_path.name
            assert metadata["file_type"] == extension[1:]
            assert metadata["file_size"] > 0
            assert len(metadata["file_hash"]) == 64

            print("Status: PASS")
            passed += 1

        except Exception as error:

            print(f"Error: {error}")
            print("Status: FAIL")
            failed += 1

    print("\nDUPLICATE DETECTION TEST")
    print("=" * 60)

    try:

        original = DATA_PATH / "sample.txt"

        with TemporaryDirectory() as temp_dir:

            duplicate = Path(temp_dir) / "renamed_sample.txt"

            shutil.copyfile(original, duplicate)

            original_hash = calculate_file_hash(original)
            duplicate_hash = calculate_file_hash(duplicate)

            print(f"Original hash:  {original_hash}")
            print(f"Duplicate hash: {duplicate_hash}")

            assert original_hash == duplicate_hash

            print("Identical file detected: PASS")

            with duplicate.open("ab") as file:
                file.write(b"\nModified document content.")

            modified_hash = calculate_file_hash(duplicate)

            print(f"Modified hash:  {modified_hash}")

            assert original_hash != modified_hash

            print("Modified file detected: PASS")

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