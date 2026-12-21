"""C6.1 and C6.2: domain_of and is_outside tests."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
from domain_filter import domain_of, is_outside


# C6.1: domain_of returns None for titles outside our four domains
def test_domain_of_none_for_clinical_and_outside():
    assert domain_of('Anesthesiologist') is None
    assert domain_of('Transactional Attorney') is None
    assert domain_of('Adult Psychiatrist') is None
    assert domain_of('Colorectal Surgeon') is None
    assert domain_of('Licensed Psychiatric Nurse Practitioner') is None
    assert domain_of('Sales Associate') is None
    assert domain_of('CDL-A Flatbed Lease Purchase Driver') is None
    assert domain_of('Nurse Consultant') is None
    assert domain_of('Warehouse Associate') is None
    assert domain_of('General Attorney (Artificial Intelligence)') is None


# C6.2: domain_of returns the right domain for in-scope titles
def test_domain_of_cs():
    assert domain_of('Software Engineer III') == 'CS'


def test_domain_of_data_analytics():
    assert domain_of('Senior Data Analyst') == 'DATA_ANALYTICS'
    assert domain_of('Data Warehouse Developer') == 'DATA_ANALYTICS'


def test_domain_of_ai():
    assert domain_of('Machine Learning Engineer') == 'AI'
    assert domain_of('AI Product Manager') == 'AI'


def test_domain_of_mba():
    assert domain_of('Product Manager') == 'MBA'
    assert domain_of('Senior Financial Analyst') == 'MBA'
