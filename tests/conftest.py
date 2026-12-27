import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def cancel_pending_summary(hass):
    """Le résumé groupé part avec un délai : on ne le laisse pas traîner."""
    yield
    from custom_components.bibliotheque.summary import async_cancel_summary

    async_cancel_summary(hass)
