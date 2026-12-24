import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ..client.client import NewerContext
from ..client.memory import GameNotReady


class ClientLoggingTest(unittest.TestCase):
    def test_normal_statuses_only_update_ui_and_real_errors_log_once(self):
        ui=SimpleNamespace(refresh_setup=Mock())
        ctx=SimpleNamespace(ui=ui)
        with patch('worlds.newer_smbwii.client.client.logger') as logger:
            for message in ('Waiting for Dolphin.', 'In level; pickups synchronized',
                            str(GameNotReady('Game snapshot changed while reading; retrying.'))):
                NewerContext.set_status(ctx,message)
            logger.info.assert_not_called()
            logger.error.assert_not_called()
            NewerContext.set_status(ctx,'Invalid gameplay event header.',error=True)
            NewerContext.set_status(ctx,'Invalid gameplay event header.',error=True)
            logger.error.assert_called_once_with('Invalid gameplay event header.')
            self.assertEqual(ctx.game_status,'Invalid gameplay event header.')
            self.assertEqual(ui.refresh_setup.call_count,5)
