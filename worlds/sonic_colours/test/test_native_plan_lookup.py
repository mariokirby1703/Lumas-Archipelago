from ..client import native_dol
import pytest


def test_digest_lookup_reuses_a_byte_verified_plan(monkeypatch):
    expected=native_dol.plan(include_luma_colors=True,ring_pickup_latch=True,early_ring_restore=True,terminal_map_refresh=True)
    native_dol.plan_for_digest.cache_clear()
    def unexpected(**kwargs):
        raise AssertionError('rebuilding an already computed plan')
    monkeypatch.setattr(native_dol,'plan',unexpected)
    assert native_dol.plan_for_digest(expected[2].hex()) is expected


@pytest.mark.parametrize('digest',[None,'bad','0'*64,'g'*64])
def test_malformed_digest_does_not_build_historical_plans(monkeypatch,digest):
    native_dol.plan_for_digest.cache_clear()
    def unexpected(**kwargs):
        raise AssertionError('building plans for an invalid signature')
    monkeypatch.setattr(native_dol,'plan',unexpected)
    with pytest.raises(ValueError,match='ABI/signature'):
        native_dol.plan_for_digest(digest)
