import os
import sys

#TLS key logging is a debugging feature HSDSync never uses. Some security software sets SSLKEYLOGFILE machine wide
#to a path Python cannot open, which breaks every HTTPS connection (and the import of requests 2.32.0 to 2.32.4).
#Must run before the imports below, as they import requests.
os.environ.pop("SSLKEYLOGFILE", None)

import Services.loggingService as loggingService
from Services.versionManager import isCurrentVersionUpToDate
import Services.updateService as updateService

from GUI.mainGUI import runMainGUI
from GUI.updaterGUI import runUpdaterGUI
from GUI.crashGUI import runCrashGUI

######### MAIN ###############
if __name__ == "__main__":

    force_update = False
    updater_mode = False
    no_update = False
    update_withPrerelease = False
    debug_mode = False

    for arg in sys.argv[1:]:
        if arg == '-updater':
            updater_mode = True
        elif arg == '-no-update':
            no_update = True
        elif arg == '-force-update':
            force_update = True
        elif arg == '-prerelease':
            update_withPrerelease = True
        elif arg == '-debug':
            debug_mode = True
    
    #INITIALISE LOGS
    loggingService.initialise_logger(debug_mode=debug_mode)

    #Check if an update has to be launched
    needs_update = force_update
    if not no_update and not force_update:
        try:
            needs_update = not isCurrentVersionUpToDate(prerelease = update_withPrerelease)
        except Exception as e:
            #GitHub unreachable, down or rate limited: start anyway, the update will be proposed at a next launch
            loggingService.warning(f"Cannot check for updates: {e}")

    try:
        if needs_update:
            updateService.downloadAndRunUpdater(prerelease = update_withPrerelease)
        #UPDATER MODE
        elif updater_mode:
            runUpdaterGUI(update_withPrerelease)
        #NORMAL MODE
        else:
            runMainGUI()
    except Exception as e:
        loggingService.error(e)
        runCrashGUI(exception=e)