"""Source adapter registry.

Legal source types (04: 5種類以上の合法的な情報源):
  Offline fixtures (deterministic, always available):
    - tourism / government / official events open-data samples
    - well-known sights chosen from the municipal lists (CC BY 4.0), and of Hyogo from the map (ODbL)
  Live real data (degrade gracefully; require network):
    - RSS feeds, YouTube public Data API
    - OpenStreetMap Overpass API (ODbL)
    - Wikidata SPARQL (CC0)
    - Configured open-data JSON URLs (per-dataset license)
    - BODIK municipal event lists (CC BY / CC0 / PDL), into the events table
    - BODIK municipal facility lists: restaurants, and admission and opening times for known spots

Network adapters never raise; failures land in collection_errors so the daily
job still succeeds on the offline sources. Disable all network fetching with
COLLECTOR_DISABLE_NETWORK=1.
"""

from __future__ import annotations

from sources.base import SourceAdapter
from sources.bodik_events import BodikEventsSource
from sources.bodik_facilities import BodikFacilitiesSource
from sources.datasets import ConfiguredDatasetsSource
from sources.events import EventsOpenDataSource
from sources.government import GovernmentOpenDataSource
from sources.map_sights import MapSightsSource
from sources.municipal_sights import MunicipalSightsSource
from sources.opendata_url import OpenDataUrlSource
from sources.overpass import OverpassSource
from sources.overpass_food import OverpassRestaurantSource
from sources.rss import RssSource
from sources.tourism import TourismOpenDataSource
from sources.wikidata import WikidataSource
from sources.youtube import YouTubeSource


def build_sources() -> list[SourceAdapter]:
    return [
        # offline fixtures — keep the daily job deterministic
        TourismOpenDataSource(),
        GovernmentOpenDataSource(),
        EventsOpenDataSource(),
        # configured municipal datasets (CSV/JSON + column mapping); ships a
        # working local sample and is extended via config/opendata_datasets.json
        ConfiguredDatasetsSource(),
        MunicipalSightsSource(),
        MapSightsSource(),
        # live real data — enrich the DB when network is available
        # (Wikidata first: OpenStreetMap then adds what it does not know)
        WikidataSource(),
        OverpassSource(),
        BodikFacilitiesSource(),
        OverpassRestaurantSource(),  # adds the restaurants the towns do not list
        OpenDataUrlSource(),
        BodikEventsSource(),
        RssSource(),
        YouTubeSource(),
    ]
