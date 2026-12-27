import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def cancel_pending_summary(hass):
    """Le résumé groupé part avec un délai : on ne le laisse pas traîner."""
    yield
    from custom_components.jakeo.summary import async_cancel_summary

    async_cancel_summary(hass)


@pytest.fixture(autouse=True)
def stop_now_watcher(hass):
    """La relecture régulière des appareils s'arrête avec le test."""
    yield
    from custom_components.jakeo.now import watcher

    watcher(hass).stop()
