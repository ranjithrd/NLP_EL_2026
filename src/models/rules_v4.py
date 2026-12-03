"""Rule classifier v4: rules v3 plus recall fixes from an audit of incidents v3 called silent.

The audit (data/external/judgements.json) used incidents outside every labelled set where
possible. v3 is kept unchanged for the record.


v2 fired when a causal connective appeared anywhere in a sentence. v3 extracts the cause
phrase next to the connective, rejects phrases that carry no reason ("an issue", "the
earlier incident"), and attributes locus from that phrase rather than the whole sentence.
Every decision is returned as an auditable trace. Tune on the silver dev split only.
"""

import json
import re

from src.paths import ALIASES_PATH

_F = re.I
AFTER = re.compile(  # effect <connective> CAUSE
    r"\b(?:due to|caused by|because of|because|triggered by|as a result of|resulted from|resulting from|result of|failed? because|owing to|stem(?:med|ming|s) from|"
    r"attribut(?:ed|able) to|traced (?:back )?to|originat(?:ed|ing) (?:from|with|in|at)|introduced (?:by|in)|"
    r"(?:root |underlying )?cause (?:of (?:the|this) (?:\w+ ){0,2}(?:was|is)|was|is|appears to be|has been (?:identified|determined|isolated|traced) (?:as|to))|"
    r"(?:preliminary |underlying )?root cause\s*[:\-–]|same (?:underlying )?cause\s*:|cause[sd]? (?:was|is)(?: determined to be)?|"
    r"(?:identified|found|determined|discovered|isolated)(?: that| to be)|tracked (?:it|this)? ?(?:down )?to|related to|following)\b\s*(?P<c>[^.;]{4,220})", _F)
BEFORE = re.compile(  # CAUSE <verb> effect
    r"(?P<c>(?:an?|the|our|this|recent|some|one|multiple|\w+)\b[^.;]{3,160}?)\s(?:(?:has |have |had |which |that |inadvertently |unexpectedly |also )*)"
    r"(?:caused|led to|resulted in|triggered|introduced|which (?:is|was) causing|is causing|was causing|are causing|were causing|led our)\b", _F)
PROVIDER = re.compile(r"\b(?:upstream|third[- ]party|our (?:\w+ ){0,3}(?:provider|partner|vendor|supplier|carrier)s?|(?:cloud|network|hosting|transit|service|infrastructure|model|connectivity|internet service|dns|email|payment|data ?center) (?:service )?(?:provider|partner|vendor|carrier)s?|vendor|external (?:provider|partner|vendor|technical|service|dependency)|downstream partner|partner(?:'s|s)? (?:issue|outage|system)|card network|issuing bank|carrier)\b", _F)
EXTERNAL_TO = re.compile(r"\b(?:issue|incident|problem|outage)s?\b[^.;]{0,30}\b(?:is|was|were|are) external to\b|\b(?:experiencing|experienced|faults? in|damage to|cut(?:s)? (?:in|to|of))\b[^.;]{0,40}\b(?:power outage|(?:undersea|subsea|submarine|fib(?:er|re)) cables?)\b", _F)
BUG_WITH = re.compile(r"\b(?:identified|found|discovered|isolated|traced)\b[^.;]{0,30}\b(?P<c>(?:a |an )?(?:bug|misconfigur\w+|regression|config\w* issue|memory leak|faulty|bad)\b[^.;]{3,120})|\b(?P<d>[Aa] (?:configuration|code|deployment|certificate|hardware|capacity) (?:issue|problem|error|change|fault)\b[^.;]{0,40}\b(?:prevented|blocked|affected)\b[^.;]{3,100})", _F)
PROVIDER_STATE = re.compile(r"\b(?:upstream|third[- ]party|our (?:\w+ ){0,3}(?:provider|partner|vendor|carrier)s?|external to)\b[^.;]{0,90}\b(?:issue|outage|incident|degrad\w*|disrupt\w*|problem|failure|is experiencing|are experiencing|experienced|originat\w*)\b|\b(?:issue|outage|incident|problem|disruption|degradation|failure|event)s?\b[^.;]{0,50}\b(?:with|at|from|by|in|on|within|affecting|impacting|external to)\b[^.;]{0,30}\b(?:upstream|third[- ]party|our (?:\w+ ){0,3}(?:provider|partner|vendor|carrier)s?)\b|\bthis (?:issue|incident) is external to\b|\b(?:believe|appears|confirmed)[^.;]{0,40}\bupstream (?:issue|problem|outage|provider)", _F)
NAMED = ["amazon web services", "aws", "microsoft azure", "azure", "google cloud", "gcp", "cloudflare", "fastly", "akamai", "github", "gitlab", "bitbucket", "openai", "anthropic", "stripe", "twilio", "okta", "auth0", "apple", "google", "microsoft", "slack", "npm", "docker hub", "docker", "cogent", "lumen", "level3", "visa", "mastercard", "salesforce", "aws lambda", "dynamodb", "sendgrid", "pagerduty", "chrome", "edge", "let's encrypt", "ec2", "s3", "deepseek", "xai", "gemini", "linode", "datadog", "snowflake"]
OWNER = {  # names that are Self; parent/sibling names count as affiliate
    "github": (["github", "npm", "copilot"], ["azure", "microsoft", "microsoft azure"]), "npm": (["npm"], ["github", "azure", "microsoft", "microsoft azure"]),
    "bitbucket": (["bitbucket", "atlassian"], ["jira", "trello"]), "jira": (["jira", "atlassian"], ["bitbucket", "trello"]), "trello": (["trello", "atlassian"], ["jira", "bitbucket"]),
    "twilio": (["twilio", "sendgrid"], ["segment"]), "segment": (["segment"], ["twilio", "sendgrid"]), "slack": (["slack"], ["salesforce"]), "linode": (["linode", "akamai"], []),
    "openai": (["openai"], []), "anthropic": (["anthropic"], []), "docker": (["docker", "docker hub"], []), "googlecloud": (["google", "google cloud", "gcp", "gemini"], []),
    "cloudflare": (["cloudflare"], []), "stripe": (["stripe"], []), "snowflake": (["snowflake"], []), "digitalocean": (["digitalocean"], [])}
HOSTS = {"aws", "amazon web services", "azure", "microsoft azure", "google cloud", "gcp", "ec2", "s3", "dynamodb", "aws lambda"}
ENV = re.compile(r"\b(?:fib(?:er|re)[^.]{0,20}(?:cut|damage)|cable cut|(?:undersea|subsea|submarine) cables?|utility power|power (?:outage|loss|failure|event|issue)|fire|weather|storm|hurricane|heat ?wave|high temperature|cooling)\b", _F)
ATTACK = re.compile(r"\b(?:ddos|denial[- ]of[- ]service|malicious|attack(?:er|s)?|abus(?:e|ive)|bad actors?|botnet|spam campaign|credential stuffing)\b", _F)
CUSTOMER = re.compile(r"\b(?:(?:an? |one |automated )(?:single |small number of |specific |automated )?(?:customer|user|tenant)s?'?s?|customer traffic|user[- ]generated|one customer)\b", _F)
DEPEND = re.compile(r"\b(?:open[- ]source|third[- ]party (?:library|package|dependency)|upstream (?:library|package|bug)|kernel bug|linux kernel|dependency)\b", _F)
LOAD = re.compile(r"\b(?:(?:increased?|high|heavy|elevated|unexpected|unusual|large|spike|surge|influx)[^.]{0,30}(?:load|traffic|demand|volume|usage|requests?|queries|jobs)|capacity (?:constraint|issue|limit|shortage)\w*)\b", _F)
INTERNAL = re.compile(r"\b(?:mis\w*config\w*|defect\w*|fault\w*|incorrect\w*|failures?|crash\w*|exhaust\w*|saturat\w*|contention|congestion|indexes|partition|gateway|host|regress\w*|implementation|rollback|limits?|our|we|internal(?:ly)?|config\w*|deploy\w*|release\w*|rollout|code|bug|regression|migration|maintenance|database|cluster|cache|caching|certificate|credential|rotation|schema|query|queries|queue|service|servers?|host|hardware|disk|memory|cpu|node|replica\w*|failover|load ?balancer|gateway|router|routing|dns|proxy|worker|index|feature flag|change|upgrade|update|automation|script|process|rate limit\w*|connection|network(?:ing)?|software|component|infrastructure|system|backend|storage|scheduler|resource|thread|lock|pod|kubernetes|redis|kafka|postgres\w*|mysql|elasticsearch|model)\b", _F)
EMPTY = re.compile(r"^(?:(?:that|an?|the|this|these|some|ongoing|recent|earlier|current|previous|known|technical|unexpected|unknown|temporary|separate|same|new|internal|underlying|above|potential|possible|isolated|intermittent)\s+)*(?:issues?|incidents?|problems?|outages?|errors?|root causes?|causes?|events?|disruptions?|degradations?|it|they|is|failures?|impact|delays?|latency|behaviou?r|source)\b(?!\s+(?:with|in|at|within|affecting our|on)\s)(?:\s*(?:,|and|that|which|is|has|was|from|for|causing|impacting|affecting|where|we|of)\b.*|\s*)$", _F)
NOT_CAUSE = re.compile(r"^(?:the (?:nature|fact|time)|(?:has been |was |is )?identified\b|up with|this (?:issue|incident)|alone|our .{0,30}\balone|continued|ongoing (?:monitoring|work|maintenance window)|our (?:monitoring|fix|mitigation|investigation|efforts)|a fix|the fix|mitigat|investigat|further|your|users|customers (?:may|should)|the (?:investigation|resolution|mitigation)|steps|instructions|workaround|some (?:users|customers)|all |any |no )", _F)
SENT_REJECT = re.compile(r"\b(?:investigat\w+|determine|identify|understand|looking into|find|confirm) (?:the |what |why |if |whether )?[^.]{0,20}(?:root cause|cause|source)\b|\bonce we (?:identify|determine)|\broot cause analysis\b|\brca\b|\bwill (?:be )?(?:shar|publish|provid)|\b(?:recovery|backlog) (?:may|will) be|\bif you (?:are|continue|have)|\bplease\b", _F)
EFFECT_ONLY = re.compile(r"\b(?:issue|issues|problem|incident|error|errors|bug)\b[^.;]{0,25}\b(?:that is |that was |which is |which was |is |was )?(?:caus(?:ing|ed)|resulting in|leading to|led to|resulted in|impacting|affecting)\b", _F)
NEG = re.compile(r"\b(?:not|never|no evidence|ruled out|isn't|wasn't|unrelated)\b[^.;]{0,40}\b(?:caused by|due to|related to|result of|upstream|security|attack|breach|malicious)\b", _F)
HEDGE = re.compile(r"\b(?:we believe|believed to|possibl[ey]|suspect\w*|appears? (?:to|that)|may (?:be|have been)|might|likely|potentially|preliminary|seems?)\b", _F)
REMEDY = re.compile(r"\b(?:roll(?:ed|ing)?[- ]?back|revert(?:ed|ing)?|restart(?:ed|ing)?|reboot(?:ed|ing)?|scal(?:ed|ing) up|added? (?:more )?capacity|failed over|disabled)\b", _F)
KNOWN = re.compile(r"\b(?:(?:root |underlying )?cause\b[^.]{0,50}\b(?:identified|determined|found|isolated|known)|(?:identified|determined|found|isolated|pinpointed|know)\b[^.]{0,30}\b(?:root |underlying )?cause\b)", _F)
MECH = re.compile(r"\b(?:exhaust\w*|deadlock|race condition|memory leak|out[- ]of[- ]memory|oom|null pointer|infinite loop|lock contention|contention|expired?|expir\w+|saturat\w*|corrupt\w*|crash\w*|thundering herd|cascad\w*|misconfigur\w*|incorrect\w*|invalid|malformed|failed (?:credential|certificate|rotation|deploy\w*|migration)|rate[- ]limit\w*|throttl\w*|stale|unbounded|timeout|overload\w*|replication lag|split[- ]brain|bug (?:in|that)|regression in|missing|deleted|removed|did not|unable to|prevent\w*)\b", _F)
TRIG = re.compile(r"\b(?:deploy\w*|release|rollout|change|update|upgrade|migration|rotation|maintenance|increase|spike|surge|failover|restart|traffic|load|configuration|routine|scheduled|expired|fire|cut)\b", _F)
COMP = re.compile(r"\b(?:database|cluster|cache|redis|kafka|mysql|postgres\w*|certificate|dns|load ?balancer|gateway|router|queue|proxy|kubernetes|api|auth\w*|storage|worker|scheduler|switch|hypervisor|host|network link|backbone|index|replica|config\w*|deployment|release|feature flag|credential|firewall|hardware|disk|data ?center|region|[a-z]+ service|[a-z]+ provider)\b", _F)


FAULT = re.compile(r"(?P<c>\b(?:(?:an?|the|our|one|some|several|two|multiple|this) )(?:[\w\-]+ ){0,8}?(?:change|bug|server|query|queries|job|workload|component|update|upgrade|migration|release|deployment|node|host|service|dependency|team|rollout|table|database|pattern|partition|fault|regression|misconfiguration)s?\b[^.;]{0,60}?\b(?:incorrectly|wrongly|erroneously|unintentionally|inadvertently|unexpectedly|exposed|overwhelm\w*|saturat\w*|exhaust\w*|throttl\w*|removed the|drove (?:high|up)|revealed a|triggered a bug|failed to (?:handle|recover|renew|rotate)|did not recover|introduced)\b[^.;]{0,120})", _F)
IDENT_AS = re.compile(r"\b(?:identified|traced|narrowed)\b[^.;]{0,40}\b(?:as|to)\s+(?P<c>(?:an?|the|our)\s[^.;]{6,150})", _F)
HIT = re.compile(r"\b(?:was|were|been) (?P<c>(?:hitting|reaching|exceeding|running out of)\s[^.;]{4,120})", _F)
EXT2 = re.compile(r"\b(?:external (?:impact|issue|outage|incident|disruption|problem)|(?:outage|issue|incident|disruption|maintenance) (?:was |is |at |that was )?(?:external to|upstream|at [A-Z]\w+)|issue was upstream|(?:has|have) (?:resolved|fixed) the (?:underlying )?issue on their (?:end|side)|not caused by [A-Z]\w+(?:'s)? (?:systems|services))", 0)
REPORT = re.compile(r"^.*?\b(?:determin\w+|identified|found|discovered|confirmed|believe|concluded|revealed|indicates?|shows?|root cause:)\s*(?:that )?", _F)


class RuleClassifierV4:
    def __init__(self):
        self.aliases = json.loads(ALIASES_PATH.read_text(encoding="utf-8"))

    def owners(self, cid):
        own, aff = OWNER.get(cid, ([cid], []))
        meta = self.aliases.get(cid, {})
        return set(own) | {cid}, set(aff) | set(meta.get("parent_affiliates", []))

    def external(self, phrase, cid):
        own, aff = self.owners(cid)
        p = phrase.lower()
        hit = next((n for n in sorted(NAMED, key=len, reverse=True) if n not in own and re.search(rf"\b{re.escape(n)}\b", p)), None)
        if hit:
            return "affiliate" if hit in aff else "infrastructure" if hit in HOSTS else "vendor"
        if DEPEND.search(p):
            return "dependency"
        if PROVIDER.search(p) and not re.search(r"\bidentity provider", p):
            return "infrastructure" if re.search(r"cloud|hosting|infrastructure|data ?center", p) else "vendor"
        for rx, sub in ((ATTACK, "attack"), (ENV, "environment"), (CUSTOMER, "customer")):
            if rx.search(p):
                return sub
        return None

    def specificity(self, phrase):
        if MECH.search(phrase) and TRIG.search(phrase) and len(phrase.split()) >= 5:
            return 3
        named = any(re.search(rf"\b{re.escape(n)}\b", phrase, _F) for n in NAMED)
        return 2 if named or MECH.search(phrase) or COMP.search(phrase) else 1

    def phrases(self, s):
        for m in AFTER.finditer(s):
            yield m.group(0).split()[0].lower(), m.group("c").strip()
        for m in BEFORE.finditer(s):
            c = REPORT.sub("", m.group("c")).strip()
            if c:
                yield "before", c

    def classify_sentence(self, s, cid):
        base = {"has_cause": False, "locus": "none", "external_subtype": "none", "specificity": 0, "epistemic": "none", "phrase": None}
        if re.search(r"\b(?:inconvenience|apologi[sz]e)\b[^.;]{0,60}\b(?:caused?|result\w*)\b|\bwhat (?:caused|triggered|led to)\b", s, _F):
            return {**base, "rule": "apology"}
        if NEG.search(s):
            return {**base, "rule": "negated"}
        for conn, c in self.phrases(s):
            if conn in ("following", "related") and not (MECH.search(c) or self.external(c, cid) or (conn == "related" and HEDGE.search(s) and COMP.search(c))):
                continue
            if conn in ("identified", "found", "determined", "discovered", "isolated") and not (MECH.search(c) or COMP.search(c)):
                continue
            if EMPTY.match(c) or NOT_CAUSE.match(c):
                continue
            if conn == "before" and re.match(r"(?:(?:however|additionally|also),? )?(?:we|our (?:\w+ ){0,2}(?:teams?|engineers?)|engineers|the changes? we|to|in order|as)\b", c, _F) and not re.search(r"\b(?:deployed|shipped|pushed|released|introduced|merged)\b", c, _F):
                continue
            if conn == "before" and (EFFECT_ONLY.search(s) or re.match(r"(?:this|it|that|which|these|the (?:issue|incident|problem|outage))\b(?!\s+\w+ (?:change|update|deployment))", c, _F)) and not self.external(c, cid):
                continue
            if SENT_REJECT.search(s) and conn != "before" and not MECH.search(c):
                continue
            if not (INTERNAL.search(c) or self.external(c, cid) or LOAD.search(c) or MECH.search(c)):
                continue
            return self._attribute(s, c, cid, f"frame:{conn}")
        if not re.search(r"\b(?:we (?:are|have|will|plan)|working (?:to|on)|going forward|to prevent|prevent (?:this|similar|future)|improv\w+|in the future|will (?:be|help)|adding|we've (?:since|added))\b", s, _F):
            for rx, name in ((IDENT_AS, "identified_as"), (HIT, "limit_hit"), (FAULT, "fault_verb")):
                m = rx.search(s)
                if m and name == "identified_as" and not (MECH.search(m.group("c")) or re.search(r"\b(?:change|bug|spike|misconfig\w*|vendor|provider|outage|regression|update)\b", m.group("c"), _F)):
                    continue
                if m and not EMPTY.match(m.group("c")):
                    return self._attribute(s, m.group("c"), cid, name)
        if EXT2.search(s):
            return self._attribute(s, "third-party " + s, cid, "external_issue")
        m = BUG_WITH.search(s)
        if m:
            c = (m.group("c") or m.group("d")).strip()
            if not EMPTY.match(c):
                return self._attribute(s, c, cid, "named_fault")
        m = re.match(r"\s*(?P<c>(?:an?|the) (?:\w+ ){0,2}(?:configuration|code|routing|network|schema) change was (?:made|deployed|applied|pushed)\b.*)", s, _F) or re.match(r"\s*(?:it|this) was (?P<c>(?:an?|our) .*)", s, _F)
        if m and (MECH.search(m.group("c")) or "change was" in m.group("c")):
            return self._attribute(s, m.group("c"), cid, "bare_fault")
        if EXTERNAL_TO.search(s):
            return self._attribute(s, s if ENV.search(s) or "cable" in s.lower() else "third-party " + s, cid, "external_to")
        if PROVIDER_STATE.search(s) and not re.search(r"\b(?:resolved|fixed|has (?:been )?(?:fixed|mitigated)|recover\w*|work\w* with|works? to|working to|coordinat\w*|patience|corrected|collaborat\w*)\b", s, _F):
            return self._attribute(s, s, cid, "provider_state")
        own, _ = self.owners(cid)
        m = re.search(r"\b(?:issues?|outage|incident|problems?|degradation|disruption)\s+(?:with|at|on|in|from|affecting)\s+(?:the )?([A-Z][\w.]+(?: [A-Z][\w.]+)?)", s)
        if m and any(n in m.group(1).lower() for n in NAMED if n not in own) and re.search(r"ongoing|current|due|because|their|status|provider|incident|outage", s, _F):
            return self._attribute(s, m.group(0), cid, "named_outage")
        if KNOWN.search(s) and not re.search(r"\b(?:once|until|when|if|to|not|yet|continu\w+ to|working to)\b[^.]{0,30}\b(?:identif|determin|find|found|isolat)", s, _F):
            return {**base, "claims_known": True, "rule": "claims_known"}
        if REMEDY.search(s):
            return {**base, "implied_internal": True, "rule": "remediation"}
        return {**base, "rule": "none"}

    def _attribute(self, s, c, cid, rule):
        sub = self.external(c, cid)
        own_fault = re.search(r"\b(?:bug|misconfigur\w*|regression|failover|race condition|deadlock|connection pool|our (?:own )?(?:service|system|code|config\w*|infrastructure|database|retry))\b", c, _F)
        if sub and re.search(r"\bmisconfigured|\bour (?:own )?(?:misconfig|bug)", c, _F):
            sub = None
        if sub and own_fault and re.search(r"\b(?:trigger\w*|expos\w*|combined with|and (?:a|an|our)|which (?:in turn|then|caused))\b", s, _F):
            locus = "mixed"
        elif sub:
            locus = "external"
        elif LOAD.search(c) and not re.search(r"\b(?:config\w*|deploy\w*|bug|change|our|database|cluster|release)\b", c, _F):
            locus = "unclear"
        else:
            strong = re.search(r"\b(?:our|we|internal(?:ly)?|config\w*|deploy\w*|release\w*|rollout|code|bug|regression|migration|maintenance|certificate|credential|schema|feature flag|change|upgrade|update|misconfig\w*|automation|database|cluster|cache|service|servers?|host|node|queue|backend|infrastructure|component|worker|replica\w*|index|hardware|disk|memory|system|software|process|model|storage|resource)\b", c, _F)
            locus = "internal" if strong else "unclear"
        return {"has_cause": True, "locus": locus, "external_subtype": sub or "none", "specificity": self.specificity(c),
                "epistemic": "hedged" if HEDGE.search(s) else "confirmed", "phrase": c, "rule": rule}

    def classify_incident(self, x):
        cid, hits, known, implied = x["company_id"], [], False, False
        rows = [("title", x.get("title", ""), -1)] + [(f"{ui}.{si}", s, ui) for ui, u in enumerate(x["updates"]) for si, s in enumerate(u["sentences"])]
        for key, s, ui in rows:
            r = self.classify_sentence(s, cid)
            known |= bool(r.get("claims_known"))
            implied |= bool(r.get("implied_internal"))
            if r["has_cause"]:
                hits.append({**r, "sentence": s, "key": key, "update": ui})
        if not hits:
            return {"incident_id": x["incident_id"], "cause_stated": False, "claims_known_unstated": known, "implied_internal": implied,
                    "locus": "none", "external_subtype": "none", "specificity": 0, "epistemic": "none", "cause_span": [], "trace": []}
        last = max(h["update"] for h in hits)  # final stated cause wins
        final = [h for h in hits if h["update"] == last]
        best = max(final, key=lambda h: h["specificity"])
        primary = [h for h in final if h["rule"] != "frame:before"] or final
        loci = {h["locus"] for h in primary}
        locus = "mixed" if "mixed" in loci or {"internal", "external"} <= loci else next((l for l in ("internal", "external") if l in loci), "unclear")
        return {"incident_id": x["incident_id"], "cause_stated": True, "claims_known_unstated": False, "implied_internal": False, "locus": locus,
                "external_subtype": next((h["external_subtype"] for h in final if h["external_subtype"] != "none"), "none") if locus in ("external", "mixed") else "none",
                "specificity": max(h["specificity"] for h in hits), "epistemic": best["epistemic"], "cause_span": [h["key"] for h in hits],
                "first_cause_update": min(h["update"] for h in hits), "trace": [{k: h[k] for k in ("key", "rule", "phrase", "locus")} for h in hits]}
