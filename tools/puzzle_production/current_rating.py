"""Current assessment envelope without producer/tool/receipt requirements.

New envelopes carry orientation v2 only. Registered 0.4 values are read by the
bounded legacy reader through validate_fields(..., legacy_value=True); an old
envelope or checked input never authorizes a new write.
"""
from copy import deepcopy
from .contract import exact_keys, digest, integer
from .authoring_package import require
from .raster_parameters import require_color_count, used_foreground
from . import catalog_rating as common, catalog_orientation as orientation, catalog_legacy as legacy

FORMAT = "picross-current-difficulty-v1"
METHOD = orientation.METHOD_ID
FIELDS = {"format","method","production_mode","current_source","logic_binding",
          "rating","compact_analysis","rating_revision","record_hash"}


def validate(value, *, definition_bytes=None, production_mode=None, active=False):
    exact_keys(value,FIELDS)
    require(value["format"]==FORMAT,"Unknown current assessment")
    require(value["method"]==METHOD,"Old or unsupported assessment method; new orientation-v2 analysis required")
    common.mode(value["production_mode"])
    require(production_mode is None or production_mode==value["production_mode"],"Assessment mode differs")
    common.source(value["current_source"]); common.binding(value["logic_binding"])
    integer(value["rating_revision"],1,1000000,"rating revision")
    common.check_hash(value,"record_hash")
    require(value["method"] == common.embedded_method(value["rating"]), "Rating method differs")
    validate_fields(value["rating"], value["compact_analysis"], value["production_mode"],
                    value["current_source"], value["logic_binding"], definition_bytes=definition_bytes, active=active)
    return value


def validate_fields(rating, analysis, production_mode, source_binding, logic_binding, *, definition_bytes, active,
                    legacy_value=False):
    """Validate stored rating fields; legacy_value admits only a registered 0.4 value."""
    method_id = common.embedded_method(rating)
    common.mode(production_mode)
    common.source(source_binding)
    common.binding(logic_binding)
    if method_id == METHOD:
        orientation.compact(analysis)
        require(analysis["analysis_hash"]==logic_binding["analysis_hash"],"Assessment logic differs")
        orientation.rating(rating, analysis, source_binding["id"])
    else:
        require(legacy_value and method_id == legacy.METHOD_ID, "Unsupported or non-registered assessment method")
        legacy.compact(analysis)
        require(analysis["analysis_hash"]==logic_binding["analysis_hash"],"Assessment logic differs")
        legacy.rating(rating, analysis, source_binding["id"])
    if not active:
        require_color_count(production_mode, analysis["structure"]["colors"])
    if definition_bytes is not None:
        data,puzzle,source,logic=common.definition(definition_bytes,method=method_id)
        require(source_binding==source and logic_binding==logic,"Stale assessment definition")
        if not active:
            require_color_count(production_mode, len(used_foreground(data["solution"])))
        else:
            require(production_mode != "mono" or len(puzzle.colors) == 1,
                    "Mono assessment has multiple colors")
        if method_id == METHOD:
            from .sd2_profiles import structure
            require(rating["source"]["engine_logic_hash"]==puzzle.logic_hash and
                    analysis["structure"]==structure(puzzle),"Stale assessment definition")
        else:
            legacy.check_definition(analysis, rating, puzzle)


def _assessment(value, method):
    result = {"format": FORMAT, "method": method, "rating_revision": 1,
              **{k: deepcopy(value[k]) for k in common.FIELDS | {"production_mode"}}}
    result["record_hash"] = digest(result)
    return validate(result)


def from_checked(value):
    """Extract the current assessment produced by the orientation-v2 import."""
    common.validate(value, active=False)
    return _assessment(value, common.method(value))


def active(value,previous=None):
    validate(value)
    if previous is not None:
        common.validate(previous)
        if all(value[k]==previous.get(k) for k in common.FIELDS|{"production_mode"}):return previous
    result=deepcopy(value)
    result["rating_revision"]=previous["rating_revision"]+1 if previous else 1
    result["record_hash"]=digest({k:v for k,v in result.items() if k!="record_hash"})
    return validate(result)
