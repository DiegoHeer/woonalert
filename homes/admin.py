from django.contrib import admin
from django.http import HttpRequest
from unfold.admin import ModelAdmin
from unfold.decorators import display

from homes import dashboard
from homes.models import Home, Match, SiteCheck


class ReadOnlyAdmin(ModelAdmin):
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False


@admin.register(Home)
class HomeAdmin(ReadOnlyAdmin):
    list_display = ["__str__", "site_name", "rent", "bedrooms", "allocation", "online", "first_seen"]
    list_filter = ["site", "online", "allocation", "municipality"]
    search_fields = ["address", "place", "municipality"]
    ordering = ["-first_seen", "-pk"]

    @display(description="site", ordering="site")
    def site_name(self, home: Home) -> str:
        return dashboard.site_name(home.site)


@admin.register(Match)
class MatchAdmin(ReadOnlyAdmin):
    list_display = ["home", "site_name", "person", "result", "answer"]
    list_filter = ["person", "home__site", "fits", "sent_at", "answer"]
    list_select_related = ["home", "person"]
    search_fields = ["home__address", "home__place"]
    ordering = ["-home__first_seen", "-pk"]
    fields = ["person", "home", "result", "remarks", "answer", "created_at"]

    @display(description="site", ordering="home__site")
    def site_name(self, match: Match) -> str:
        return dashboard.site_name(match.home.site)

    @display(description="result", ordering="sent_at")
    def result(self, match: Match) -> str:
        return dashboard.result(match)

    @display(description="remarks")
    def remarks(self, match: Match) -> str:
        return dashboard.in_words(match.warnings)


@admin.register(SiteCheck)
class SiteCheckAdmin(ReadOnlyAdmin):
    list_display = ["started_at", "site_name", "ok", "home_count", "skipped_count", "error"]
    list_filter = ["site", "ok", "started_at"]
    ordering = ["-pk"]

    @display(description="site", ordering="site")
    def site_name(self, check: SiteCheck) -> str:
        return dashboard.site_name(check.site)
