from harness import ValidationHarness


def main() -> None:
    result = ValidationHarness().run_release_validation(seed=1, count=2)
    print(result.to_json())


if __name__ == "__main__":
    main()
