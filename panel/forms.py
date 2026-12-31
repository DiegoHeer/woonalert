from collections.abc import Iterable
from typing import Any

from django import forms

from bot.setup import QUESTIONS
from panel.words import short_site_name
from people.models import Person
from sites.registry import READERS

NUMBERS = ("max_rent", "min_bedrooms", "people", "income", "birth_year")


class Towns(forms.CheckboxSelectMultiple):
    template_name = "panel/_towns.html"


class OpenedTowns(forms.MultipleHiddenInput):
    """Sends an empty value too: else "no towns" and "not known" look the same."""

    def format_value(self, value: list[str] | None) -> list[str]:
        return ["", *(value or [])]

    def value_from_datadict(self, *args: Any) -> list[str]:
        return [town for town in super().value_from_datadict(*args) or [] if town]


class TownsField(forms.MultipleChoiceField):
    widget = Towns
    hidden_widget = OpenedTowns


class PersonForm(forms.ModelForm):
    municipalities = TownsField(
        label="Towns",
        choices=[(reader.name, [(town, town) for town in reader.municipalities]) for reader in READERS.values()],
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
        return sorted(self.cleaned_data["municipalities"])

    def clean(self) -> dict[str, Any]:
        values = super().clean()
        # What the admin did not change can be newer in the database, from the chat.
        values |= {field: getattr(self.instance, field) for field in values if field not in self.changed_data}
        if self.instance.setup_done and values.get("municipalities") == []:
            self.add_error("municipalities", "Choose at least one town.")
        for field in NUMBERS:
            low, high = self._limits(field)
            if values.get(field) is not None and not low <= values[field] <= high:
                self.add_error(field, f"Choose a number from {low} to {high}.")
        if "people" in values and values.get("children", 0) >= values["people"]:
            self.add_error("children", f"One person must be an adult. The number of people is {values['people']}.")
        return values

    def values_of(self, fields: Iterable[str]) -> dict[str, Any]:
        return {field: self.cleaned_data[field] for field in fields}

    def _limits(self, field: str) -> tuple[int, int]:
        """The same limits as in the chat."""
        question = QUESTIONS[field]
        numbers = question.typed or [int(value) for value, _text in question.choices(self.instance)]
        return numbers[0], numbers[-1]


class TokenForm(forms.Form):
    token = forms.CharField(label="Token", widget=forms.TextInput({"autocomplete": "off", "spellcheck": "false"}))


class NewPersonForm(forms.ModelForm):
    class Meta:
        model = Person
        fields = ["name", "language"]


class HomeFilters(forms.Form):
    q = forms.CharField(
        label="Street or town", max_length=100, required=False, widget=forms.TextInput({"type": "search"})
    )
    person = forms.ModelChoiceField(Person.objects.order_by("name", "pk"), empty_label="Everyone", required=False)
    site = forms.ChoiceField(
        choices=[("", "Both sites"), *((code, short_site_name(code)) for code in READERS)], required=False
    )
    result = forms.ChoiceField(choices=[("", "All"), ("sent", "Sent"), ("hidden", "Hidden")], required=False)
    day = forms.DateField(required=False)

    def chosen(self) -> dict[str, Any]:
        """The filters to use. One that makes no sense is left out."""
        self.is_valid()
        chosen = {name: self.cleaned_data.get(name) or None for name in self.fields}
        return chosen | {"q": chosen["q"] or "", "day": chosen["day"] if chosen["result"] == "sent" else None}
