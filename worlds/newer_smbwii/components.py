from worlds.LauncherComponents import Component, SuffixIdentifier, Type, components, launch
from .Items import GAME


def run_client(*args):
    from .client.client import launch_client
    launch(launch_client, name="Newer SMBW Client", args=args)


components.append(Component("Newer SMBW Client", func=run_client, component_type=Type.CLIENT,
                            file_identifier=SuffixIdentifier(".apnewersmbw"), game_name=GAME,
                            description="Select a seed, cache Newer v1.30, prepare and launch the game prototype."))
