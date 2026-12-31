from typing import Any

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.http import HttpRequest
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from unfold.decorators import action, display
from unfold.widgets import UnfoldAdminCheckboxSelectMultipleWidget

from bot.notify import send_text
from bot.setup import QUESTIONS, changes_text
from homes.checking import save_and_judge
from people.models import Person
from sites.registry import READERS

NUMBERS = ("max_rent", "min_bedrooms", "people", "income", "birth_year")


class PersonForm(forms.ModelForm):
    municipalities = forms.MultipleChoiceField(
        label="Towns",
        choices=[(reader.name, [(town, town) for town in reader.municipalities]) for reader in READERS.values()],
        widget=UnfoldAdminCheckboxSelectMultipleWidget,
        required=False,
    )

    class Meta:
        help_texts = {
            "max_rent": "Basic rent a month. Empty: no maximum.",
            "income": "Empty: homes with an income limit get a warning.",
            "birth_year": "Empty: homes with an age limit get a warning.",
        }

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

    def _limits(self, field: str) -> tuple[int, int]:
        """The same limits as in the chat."""
        question = QUESTIONS[field]
        numbers = question.typed or [int(value) for value, _text in question.choices(self.instance)]
        return numbers[0], numbers[-1]


@admin.register(Person)
class PersonAdmin(ModelAdmin):
    form = PersonForm
    fields = ["name", "status", "active", *QUESTIONS]
    readonly_fields = ["status"]
    list_display = ["name", "status", "language", "town_count"]
    search_fields = ["name"]
    actions_submit_line = ["create_invite"]

    @display(description="status")
    def status(self, person: Person) -> str:
        if not person.chat_id:
            return "Not joined yet"
        if not person.setup_done:
            return "Setup not finished"
        return "Gets homes" if person.active else "Paused"

    @display(description="towns")
    def town_count(self, person: Person) -> int:
        return len(person.municipalities)

    @action(description="Save and create invite link")
    def create_invite(self, request: HttpRequest, person: Person) -> None:
        try:
            link = person.invite()
        except ImproperlyConfigured as error:
            messages.error(request, str(error))
            return
        text = 'Send this link to {}. It works once: <a class="underline" href="{}">{}</a>'
        messages.success(request, format_html(text, person.name, link, link))

    def save_model(self, request: HttpRequest, person: Person, form: PersonForm, change: bool) -> None:
        changed = [field for field in form.changed_data if field in ("active", *QUESTIONS)]
        if change and changed:
            values = {field: getattr(person, field) for field in form.changed_data}
            transaction.on_commit(lambda: self._change(request, person, changed, values))
        else:
            super().save_model(request, person, form, change)

    def _change(self, request: HttpRequest, person: Person, changed: list[str], values: dict[str, Any]) -> None:
        if person.chat_id:
            self._tell(request, person, changed)
        save_and_judge(person, **values)  # last, so that new homes arrive after the message

    def _tell(self, request: HttpRequest, person: Person, changed: list[str]) -> None:
        if send_text(person.chat_id, changes_text(person, changed)):
            messages.success(request, f"{person} got a message about the change.")
        else:
            messages.warning(request, f"The change is saved, but the message to {person} could not be sent.")

    def get_deleted_objects(self, people: Any, request: HttpRequest) -> tuple:
        # Matches are read-only in the panel, but they must go together with their person.
        objects, counts, _missing_permissions, protected = super().get_deleted_objects(people, request)
        return objects, counts, set(), protected

    # The history of the admin would keep the name of a person who erased their data.
    def log_addition(self, *args: Any) -> None: ...

    def log_change(self, *args: Any) -> None: ...

    def log_deletions(self, *args: Any) -> None: ...
