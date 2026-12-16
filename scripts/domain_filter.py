"""Keep only postings in the pipeline's four domains, judged by job title.

domain_of(title) -> 'AI', 'DATA_ANALYTICS', 'CS', 'MBA' or None (not one of ours)
is_outside(title) -> True for titles that clearly belong to another occupation (clinical, legal, trades ...)
"""
import re

DOMAIN_FILTER_VERSION = 'four-domain-v1'


def _p(*terms):
    return re.compile(r'(?<![a-z0-9])(?:' + '|'.join(terms) + r')(?![a-z0-9])', re.I)


# Other occupations. Checked first, so "Nurse Consultant" or "Attorney, AI" is never kept.
OUTSIDE = _p(
    r'physicians?', r'm\.?d\.?/d\.?o\.?', r'surgeons?', r'surgery', r'dentists?', r'dental', r'orthodontists?',
    r'psychiatrists?', r'psychiatric', r'psychologists?', r'an[a]?esthe\w*', r'crna', r'nurses?', r'nursing', r'rn', r'lpn', r'cna', r'apn', r'crnp',
    r'practitioners?', r'physician assistants?', r'pharmacists?', r'pharmacy (?:technicians?|managers?|interns?|operations managers?)', r'therapists?', r'veterinar\w*', r'phlebotom\w*',
    r'perfusionists?', r'(?:cardi|radi|neur|dermat|ur|gastroenter|ophthalm|path|hemat|pulmon|endocrin|nephr|rheumat|gynec)ologists?',
    r'oncologists?', r'optometrists?', r'podiatrists?', r'hospitalists?', r'caregivers?', r'home health', r'medical (?:officer|director|assistant)',
    r'social workers?', r'counsel(?:or|ors)?', r'attorneys?', r'lawyers?', r'paralegals?', r'teachers?', r'tutors?', r'professors?',
    r'drivers?', r'cdl(?:-a)?', r'truck (?:drivers?|based)', r'mechanics?', r'electricians?', r'plumbers?', r'hvac', r'carpenters?', r'welders?',
    r'cooks?', r'chefs?', r'front of house', r'food (?:and|&) beverage', r'restaurant(?: \w+)? (?:managers?|supervisors?|operations managers?)', r'servers?(?= (?:assistant|and|-|/|\())', r'baristas?', r'cashiers?', r'janitor\w*', r'custodian\w*', r'housekeep\w*',
    r'security guards?', r'(?<!systems )(?<!it )(?<!information )security officers?', r'police', r'sales associates?', r'retail (?:associates?|sales|clerks?|operations managers?|experience specialists?|store managers?)', r'warehouse (?:associates?|workers?|operations managers?|managers?|supervisors?)',
)

# Selling or building jobs that only mention one of our fields. Used for the Philadelphia collection only.
NOT_OURS = _p(r'account (?:executives?|managers?|directors?)', r'sales', r'(?:structural|civil|mechanical|electrical) (?:engineers?|project)',
              r'construction', r'land acquisition', r'recruiters?', r'patent')

AI_TERMS = (r'a\.?i\.?', r'artificial intelligence', r'machine learning', r'ml', r'ml/ai', r'ai/ml', r'mlops', r'llms?', r'nlp', r'natural language',
            r'deep learning', r'computer vision', r'reinforcement learning', r'generative', r'gen ?ai', r'prompt engineers?', r'applied scientists?')
AI = _p(*AI_TERMS)
DATA = _p(r'data (?:analysts?|scientists?|science|engineers?|engineering|architects?|analytics|visuali[sz]ation|modell?ers?|warehouse|governance|management|strategist)',
          r'analytics', r'business intelligence', r'bi', r'power ?bi', r'tableau', r'statisticians?', r'statistical programmers?', r'biostatisticians?',
          r'quantitative (?:analysts?|research(?:ers?)?|developers?)', r'reporting analysts?', r'big data', r'etl')
CS = _p(r'software', r'developers?', r'programmers?', r'devops', r'devsecops', r'sre', r'site reliability', r'cloud', r'cyber ?security', r'cyber',
        r'information security', r'security (?:engineers?|architects?|analysts?)', r'computer (?:scientists?|science|programmers?)', r'information technology', r'i\.?t\.?(?= (?:specialists?|managers?|directors?|analysts?|support|engineers?|architects?|project|systems?|security|infrastructure|business|operations|administrators?|consultants?|service))',
        r'systems? (?:administrators?|engineers?|architects?)', r'network (?:engineers?|administrators?|architects?|analysts?)', r'platform engineers?', r'(?:solutions?|enterprise|technical|application|applications) architects?',
        r'full[ -]?stack', r'front[ -]?end', r'back[ -]?end', r'web (?:developers?|engineers?)', r'database', r'sql', r'java', r'python', r'\.net', r'salesforce (?:developers?|administrators?|architects?|engineers?)',
        r'(?:qa|test|automation) engineers?(?= |$)', r'firmware', r'embedded', r'ios', r'android', r'azure', r'aws', r'scrum masters?')
MBA = _p(r'(?:product|program|programme) managers?', r'product owners?', r'(?:strategy|(?<!risk )management|business) (?:consultants?|analysts?|consulting)', r'business (?:systems? )?analysts?',
         r'strategy(?: \w+){0,2} (?:managers?|directors?|analysts?|consultants?|associates?|leads?)', r'strategic (?:planning|initiatives)', r'head of product(?! marketing)', r'consultant,? (?:- )?strategy', r'corporate strategy', r'corporate development', r'(?:director|head|manager|vp|vice president),?(?: of)? (?:\w+ ){0,2}strategy',
         r'operations (?:managers?|analysts?|research analysts?)', r'(?:financial|finance|budget|investment|pricing) analysts?', r'program analysts?', r'fp&a', r'director of operations')


def is_outside(title):
    return bool(OUTSIDE.search(title or ''))


def domain_of(title):
    t = title or ''
    if is_outside(t) or NOT_OURS.search(t):
        return None
    for name, pat in (('AI', AI), ('DATA_ANALYTICS', DATA), ('CS', CS), ('MBA', MBA)):
        if pat.search(t):
            return name
    return None
