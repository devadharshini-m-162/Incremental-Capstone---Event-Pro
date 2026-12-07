import unittest

from exception import VenueCapacityExceededError
from main.main_module import MainModule


class MainModuleTests(unittest.TestCase):
    def test_invalid_main_choices_are_reported_and_exit_is_available(self) -> None:
        answers = iter(["not-a-number", "10", "0"])
        output: list[str] = []

        MainModule(lambda _: next(answers), output.append).run()

        self.assertTrue(any("Invalid option" in line for line in output))
        self.assertTrue(any("Exiting EventPro" in line for line in output))

    def test_numeric_prompt_retries_invalid_values(self) -> None:
        answers = iter(["three", "3"])
        output: list[str] = []
        module = MainModule(lambda _: next(answers), output.append)

        self.assertEqual(module._read_int("Count: ", minimum=1), 3)
        self.assertTrue(any("whole number" in line for line in output))

    def test_custom_exception_is_reported_without_leaving_submenu(self) -> None:
        answers = iter(["1", "0"])
        output: list[str] = []
        module = MainModule(lambda _: next(answers), output.append)
        actions = {
            "1": (
                "Trigger expected domain rejection",
                lambda: (_ for _ in ()).throw(
                    VenueCapacityExceededError("Venue is full.")
                ),
            )
        }

        module._run_submenu("Test Menu", actions)

        self.assertTrue(
            any("Operation could not be completed" in line and "Venue is full" in line for line in output)
        )

    def test_eof_exits_cleanly(self) -> None:
        output: list[str] = []

        def closed_input(_: str) -> str:
            raise EOFError

        MainModule(closed_input, output.append).run()

        self.assertTrue(any("Input closed" in line for line in output))


if __name__ == "__main__":
    unittest.main()