"""Conservative paraphrase checks for simple Python expressions."""
import re


def flag_matches(value, text):
    value, _, action = value.partition(" -> ")
    flag = value.split()[-1].casefold()
    effect = {"deny_access": "denied", "allow_access": "allowed", "grant_access": "granted"}.get(action)
    if effect:
        text = re.sub(rf" (?:are|get) {effect} access$", "", text)
    negative = value.startswith("not ")
    state = "false|falsy|off" if negative else "true|truthy|on"
    name = re.escape(flag)
    # Only reduce a single condition. Negation and alternative triggers change its meaning.
    if not re.search(r"\b(?:not|never|no|unless|or|but|without|skips?|fails?|\w+n['’]t)\b", text):
        clause = re.split(r"\b(?:whenever|when|if|provided that)\s+", text)
        if len(clause) <= 2 and not re.search(r"[.!?]|\b(?:true|false|truthy|falsy)\b", clause[0] if len(clause) == 2 else ""):
            if re.fullmatch(rf"(?:the )?{name} (?:is |evaluates to |must be |has a )"
                            rf"(?:{state})(?: truth value)?", clause[-1]):
                return True
    if re.fullmatch(rf"(?:(?:if|when) )?{name} (?:is |== )(?:{state})", text):
        return True
    if text == value.casefold():
        return True
    if not flag.startswith("is_"):
        return False
    role = re.escape(flag[3:].replace("_", " "))
    if negative:
        return bool(re.fullmatch(
            rf"(?:only )?(?:non[- ]{role}s?|(?:if |when )?(?:the )?(?:user|person|caller) "
            rf"(?:is not|isn't) (?:an? )?{role})", text))
    return bool(re.fullmatch(rf"(?:only |if |when )?(?:(?:the )?(?:user|person|caller) is )?(?:an? )?{role}s?", text))


def filter_matches(value, text):
    _, _, source, _, *test = value.casefold().split()
    attribute = test[-1].removeprefix("is_").replace("_", " ")
    opposite = {"active": "inactive", "inactive": "active", "enabled": "disabled",
                "disabled": "enabled"}.get(attribute)
    keep, drop = (opposite, attribute) if test[0] == "not" else (attribute, opposite)
    noun = re.escape(source.replace("_", " "))
    for adjective, verbs, result in (
        (keep, r"keeps?|includes?|retains?", r"kept|included|retained"),
        (drop, r"excludes?|removes?|skips?|filters? out", r"excluded|removed|skipped|filtered out|left out"),
    ):
        if adjective is None:
            continue
        group = rf"{re.escape(adjective)} (?:{noun}|items|entries|elements|ones)"
        if re.fullmatch(rf"(?:(?:we|it) )?(?:{verbs}) (?:only )?(?:the )?{group}", text):
            return True
        if re.fullmatch(rf"(?:only )?(?:the )?{group} (?:are|get) (?:{result})(?: from the (?:list|result))?", text):
            return True
    return bool(keep and text == f"only {keep} {source.replace('_', ' ')}")


def rate_matches(value, text):
    target, _, rate, _, base, *bound = value.casefold().split()
    target = re.escape(target.replace("_", " "))
    base = re.escape(base.replace("_", " "))
    text = text.replace("_", " ").replace("’", "'")
    text = re.sub(rf"^(?:the )?{target} (?:is |equals |=[ ]?)(?:calculated by )?", "", text)
    text = re.sub(r"^taking (?:the )?", "", text)
    zeros = r"0*" if "." in rate else r"(?:\.0+)?"
    percent = rf"{re.escape(rate[:-1])}{zeros}\s*(?:%|percent)"
    amount = rf"(?:{percent} of (?:the )?{base}|(?:the )?{base}'s {percent})"
    if not bound:
        return bool(re.fullmatch(amount, text))
    direction, _, limit = bound
    choice = r"min(?:imum)?|lesser|smaller|lower" if direction == "capped" else r"max(?:imum)?|greater|larger|higher"
    if re.fullmatch(rf"(?:the )?(?:{choice}) of (?:{amount} and {limit}|{limit} and {amount})", text):
        return True
    qualifier = r"capped at|up to|at most|with a cap of" if direction == "capped" else r"floored at|at least|with a floor of"
    return bool(re.fullmatch(rf"{amount},? (?:{qualifier}) {limit}", text))


MATCHERS = {"flag": flag_matches, "filter": filter_matches, "rate": rate_matches}
