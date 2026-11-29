import os
import sys

import pytest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_CSV_DIR = os.path.join(ROOT_DIR, 'sample_csv')

# テスト対象のスクリプトを import できるようにする
sys.path.insert(0, ROOT_DIR)


@pytest.fixture
def sample_address_csv():
    return os.path.join(SAMPLE_CSV_DIR, 'address_list.csv')


@pytest.fixture
def sample_owner_csv():
    return os.path.join(SAMPLE_CSV_DIR, 'owner_info.csv')
