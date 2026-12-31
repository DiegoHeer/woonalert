from collections.abc import Iterable
from typing import Any

from django import forms

from bot.setup import QUESTIONS
from people.models import Person
from sites.registry import READERS

NUMBERS = ("max_rent", "min_bedrooms", "people", "income", "birth_year")


class Towns(forms.CheckboxSelectMultiple):
    template_name = "panel/_towns.html"


class PersonForm(forms.ModelForm):
    municipalities = forms.MultipleChoiceField(
        label="Towns",
        choices=[(reader.name, [(town, town) for town in reader.municipalities]) for reader in READERS.values()],
        widget=Towns,
        required=False,
    )

    class Meta:
        model = Person
        fields = ["name", *QUESTIONS]
        help_texts = {
            "max_rent": "Basic rent a month. Empty: no maximum.",
            "income": "Empty: homes with an income limit get a warning.",
            "birth_year": "Empty: homes with an age limit get a warning.",
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        rent = self.instance.max_rent
        if rent is not None and rent == int(rent):
            self.initial["max_rent"] = int(rent)
        for field in self.fields.values():
            field.show_hidden_initial = True  # else a change in the chat meanwhile is undone

    def clean_municipalities(self) -> list[str]:
        towns = sorted(self.cleaned_data["municipalities"])
        if self.instance.setup_done and not towns:
            raise forms.ValidationError("Choose at least one town.")
        return towns

    def clean(self) -> dict[str, Any]:
        values = super().clean()
        for field in NUMBERS:
            low, high = self._limits(field)
            if values.get(field) is not None and not low <= values[field] <= high:
                self.add_error(field, f"Choose a number from {low} to {high}.")
        if "people" in values and values.get("children", 0) >= values["people"]:
            self.add_error("children", "At least one person must be an adult.")
        return values

    def values_of(self, fields: Iterable[str]) -> dict[str, Any]:
        return {field: self.cleaned_data[field] for field in fields}

    def _limits(self, field: str) -> tuple[int, int]:
        """The same limits as in the chat."""
        question = QUESTIONS[field]
        numbers = question.typed or [int(value) for value, _text in question.choices(self.instance)]
        return numbers[0], numbers[-1]


class NewPersonForm(forms.ModelForm):
    class Meta:
        model = Person
        fields = ["name", "language"]
