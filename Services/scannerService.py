import Services.loggingService as loggingService
from Services.configurationService import getConf, customPhotoSyncIsActive, getCockpitNotesPacks, setCockpitNotesPacks, GAMES, getInstalledGames, isGameConfigured
import Services.localService as localService
import Services.remoteService as remoteService
from Services.subscriptionsService import getAllSubcriptions
from Services.messageBrocker import MessageBrocker

class CockpitNoteUpdate:
    """A cockpit note to install, and the pack it comes from"""
    def __init__(self, note: remoteService.RemoteCockpitNote, pack: remoteService.RemoteCockpitNotesPack, aircraftFolder: str):
        self.note = note
        self.pack = pack
        #folder of the aircraft in the game: the existing one when there is one (folder names are case insensitive)
        self.aircraftFolder = aircraftFolder

class ScanResult:
    def __init__(self):
        self.subscribedSkins = list[remoteService.RemoteSkin]()
        self.missingSkins = list[remoteService.RemoteSkin]()
        self.toBeUpdatedSkins = list[remoteService.RemoteSkin]()
        self.toBeRemovedSkins= list[localService.LocalSkin]()
        self.previouslyInstalledSkins = list[localService.LocalSkin]()
        self.toBeUpdatedCockpitNotes = list[CockpitNoteUpdate]()
        #selected packs that cannot be found online anymore (config entries), or whose game is not installed
        self.unavailableCockpitNotesPacks = list[dict]()
        self.skippedCockpitNotesPacks = list[remoteService.RemoteCockpitNotesPack]()
        #subscribed skins of games that are not installed (or whose path is not configured), not synchronized
        self.skippedSkinsPerGame = dict[str, list[remoteService.RemoteSkin]]()
        #subscribed skins with no variant matching the censorship setting (Restricted-only skins with censorship on), not synchronized
        self.skippedCensoredSkins = list[remoteService.RemoteSkin]()

    def getDiskUsageStats(self):
        return {
            "subscribedSkinsSpace":sum([skin.size_in_b() for skin in self.subscribedSkins]),
            "missingSkinsSpace": sum([skin.size_in_b() for skin in self.missingSkins]),
            "toBeUpdatedSkinsSpace": sum([skin.size_in_b() for skin in self.toBeUpdatedSkins]),
            "toBeRemovedSkinsSpace": localService.getSpaceUsageOfLocalSkinCatalog(self.toBeRemovedSkins),
            "previouslyInstalledSkinsSpace": localService.getSpaceUsageOfLocalSkinCatalog(self.previouslyInstalledSkins),
            "toBeUpdatedCustomPhotos": sum([update.note.size_in_b() for update in self.toBeUpdatedCockpitNotes])
        }
    
    def toString(self):
        returnString = ""

        diskSpaceStats = self.getDiskUsageStats()


        if customPhotoSyncIsActive():
            returnString += f"\n************ Cockpit notes ************\n"
            returnString += f"Selected packs (by priority) : {' > '.join(pack['title'] for pack in getCockpitNotesPacks())}\n\n"
            for pack in self.unavailableCockpitNotesPacks:
                returnString += f"<chocolate>Pack \"{pack['title']}\" is no longer available on HSD: remove it from the parameters</chocolate>\n"
            for pack in self.skippedCockpitNotesPacks:
                reason = "invalid game folder" if isGameConfigured(pack.game()) else "game folder not configured"
                returnString += f"<chocolate>Pack \"{pack.title()}\" skipped: {reason} (see parameters)</chocolate>\n"
            if len(self.toBeUpdatedCockpitNotes) == 0:
                returnString += "<bold>All cockpit notes are up to date</bold>\n"
            else:
                returnString += f"<bold>{len(self.toBeUpdatedCockpitNotes)} cockpit notes are to be updated ({bytesToString(diskSpaceStats['toBeUpdatedCustomPhotos'])})</bold>\n"

        for game, skippedSkins in self.skippedSkinsPerGame.items():
            reason = "invalid game folder" if isGameConfigured(game) else "game folder not configured"
            returnString += f"\n<chocolate>{len(skippedSkins)} {GAMES[game]['label']} skin(s) skipped: {reason} (see parameters)</chocolate>\n"

        if len(self.skippedCensoredSkins) > 0:
            returnString += f"\n<chocolate>{len(self.skippedCensoredSkins)} skin(s) skipped: only available with restricted symbols, and censorship is on (see parameters)</chocolate>\n"

        returnString += f"\nMissing skins ({bytesToString(diskSpaceStats['missingSkinsSpace'])}) :\n"
        for skin in self.missingSkins:
            returnString += f"<blue>{skin.name()}</blue>\n"
        if len(self.missingSkins) == 0:
            returnString +="- None -\n"

        returnString += f"\nTo be updated skins ({bytesToString(diskSpaceStats['toBeUpdatedSkinsSpace'])}) :\n"
        for skin in self.toBeUpdatedSkins:
            returnString += f"<blue>{skin.name()}</blue>\n"
        if len(self.toBeUpdatedSkins) == 0:
            returnString +="- None -\n"

        afterUpdateDiskSpace = diskSpaceStats["subscribedSkinsSpace"]

        returnString += f"\n********** Unregistered skins ********** ({bytesToString(diskSpaceStats['toBeRemovedSkinsSpace'])})"

        returnString += "\n"
        
        for skin in self.toBeRemovedSkins:
            returnString += f"<chocolate>{skin.name}</chocolate>\n"
        if len(self.toBeRemovedSkins) == 0:
            returnString +="- None -\n"

        returnString += "\n*********** Disk space analysis ***********\n\n"
        
        beforeUpdateDiskSpace = diskSpaceStats["previouslyInstalledSkinsSpace"]

        toBeDownloaded = diskSpaceStats["toBeUpdatedSkinsSpace"] + diskSpaceStats["missingSkinsSpace"] + diskSpaceStats["toBeUpdatedCustomPhotos"]

        #if unregistered skins are not deleted, count them it the final space
        unregistered_remove_message = "will be removed"
        if not getConf("autoRemoveUnregisteredSkins"):
            unregistered_remove_message = "won't be removed"
            afterUpdateDiskSpace += diskSpaceStats["toBeRemovedSkinsSpace"]

        spaceDelta = afterUpdateDiskSpace - beforeUpdateDiskSpace
        

        if self.IsSyncUpToDate():
            returnString += f"Disk space used by your skins : {bytesToString(beforeUpdateDiskSpace)}\n"
            returnString += f"Disk space used by your unregistered skins : {bytesToString(diskSpaceStats['toBeRemovedSkinsSpace'])}"
        else:
            returnString += f"Disk space used by your skins (before update) : {bytesToString(beforeUpdateDiskSpace)}\n"
            returnString += f"Disk space used by your unregistered skins ({unregistered_remove_message}): {bytesToString(diskSpaceStats['toBeRemovedSkinsSpace'])}\n"
            returnString += f"Disk space used by your skins (after update) : {bytesToString(afterUpdateDiskSpace)} ({bytesToString(spaceDelta, forceSign=True)})"
        
        
        returnString += "\n\n<bold>*************** Scan result ***************</bold>\n\n"
        if self.IsSyncUpToDate():
            returnString += "<green><bold>Skins are up to date.</bold></green>\n"
        else:
            returnString += "<red><bold>Synchronisation required!</bold></red>\n"
            returnString += f"<bold>To be downloaded : {bytesToString(toBeDownloaded)}</bold>\n"

        return returnString 
    
    def IsSyncUpToDate(self):
        if len(self.missingSkins) != 0:
            return False
        if len(self.toBeUpdatedSkins) != 0:
            return False
        if getConf("autoRemoveUnregisteredSkins") and len(self.toBeRemovedSkins) != 0:
            return False
        if len(self.toBeUpdatedCockpitNotes) > 0:
            return False
        return True

def bytesToString(bytesSize: int, forceSign: bool = False):
    
    file_size_bytes = abs(bytesSize)
    sign = "" 
    if bytesSize < 0:
        sign = "-"
    elif bytesSize > 0 and forceSign:
        sign = "+"

    file_size_kb = file_size_bytes / 1024

    if file_size_kb < 1:
        return f"{sign}{file_size_bytes} B"

    file_size_mb = file_size_kb / 1024

    if file_size_mb < 1:
        return f"{sign}{file_size_kb:.2f} KB"
    
    file_size_gb = file_size_mb / 1024

    if file_size_gb < 1:
        return f"{sign}{file_size_mb:.2f} MB"
    
    return f"{sign}{file_size_gb:.2f} GB"

def scanSkins():
    loggingService.info("START SCAN")
    scanResult = ScanResult()

    #get the local skins list in memory
    scanResult.previouslyInstalledSkins = localService.getSkinsList()
    
    #load all subscriptions and merge all skins in one list
    installedGames = getInstalledGames()
    subscribedCollectionList = getAllSubcriptions()
    skins_ids = []
    for collection in subscribedCollectionList:
        if not collection.active:
            loggingService.info(f"Unactive subscribed collection : {collection.name}")
            continue    
        
        loggingService.info(f"Subscribed collection : {collection.name}")
        for skin in collection.skins:
            #do not load the same skin twice
            if skin.id() in skins_ids:
                continue
            skins_ids.append(skin.id())
            #skins of a game that is not installed cannot be synchronized
            if skin.game() not in installedGames:
                scanResult.skippedSkinsPerGame.setdefault(skin.game(), []).append(skin)
                continue
            #with censorship on, a skin with only a Restricted variant has nothing to install (an installed copy is unregistered)
            if skin.get_variant_regarding_censorship_configuration() is None:
                scanResult.skippedCensoredSkins.append(skin)
                continue
            scanResult.subscribedSkins.append(skin)
    
    #then check if we can find the remote skin matching with the local skin
    
    #initialise result collections
    scanResult.missingSkins = list[remoteService.RemoteSkin]()
    scanResult.toBeUpdatedSkins = list[remoteService.RemoteSkin]()

    for remoteSkin in scanResult.subscribedSkins:
        foundLocalSkin = None
        for localSkin in scanResult.previouslyInstalledSkins:
            #not the same game or A/C, no match
            if remoteSkin.game() != localSkin.game or remoteSkin.game_asset_code() != localSkin.game_asset_code:
                continue
            
            #not the same skin name, no match
            if remoteSkin.name() != localSkin.name:
                continue
            
            #there is a match !
            foundLocalSkin = localSkin
                            
            #the skins is already there. Up to date ? 
            skinAsToBeUpdated = False

            for dds_file in remoteSkin.dds_files():
                #search the corresponding local file and if any difference is identified, then mark the skin as to be updated
                matching_local_file = None
                for local_dds_file in localSkin.dds_files:
                    if local_dds_file.fileName == dds_file.destination_name:
                        matching_local_file = local_dds_file
                        break
                
                if matching_local_file is None:
                    skinAsToBeUpdated = True
                    break
                
                if matching_local_file.fileMd5 != dds_file.md5:
                    skinAsToBeUpdated = True
                    break
            
            #if any modification has to be made, put the skin in the list to be updated
            if skinAsToBeUpdated:
                scanResult.toBeUpdatedSkins.append(remoteSkin)

            #and then no need to pursue the research as if we are there, we have found a match
            break
        
        if not foundLocalSkin:
            scanResult.missingSkins.append(remoteSkin)

    #Then list all local skins not present in the remote skins
    for localSkin in scanResult.previouslyInstalledSkins:
        foundRemoteSkin = None

        for remoteSkin in scanResult.subscribedSkins:
            if remoteSkin.game() == localSkin.game and remoteSkin.game_asset_code() == localSkin.game_asset_code: #prefiltering to optimize search
                #TODO: Manage orphans skins
                if remoteSkin.name() == localSkin.name:
                    foundRemoteSkin = remoteSkin
                    break

        #the skin cannot be found
        if foundRemoteSkin is None:
            scanResult.toBeRemovedSkins.append(localSkin)

    loggingService.info("END SCAN")
    return scanResult


def scanCustomPhotos(scanResult: ScanResult):
    installedGames = getInstalledGames()

    #load the selected packs, by priority order
    selectedPacks = getCockpitNotesPacks()
    loadedPacks = list[remoteService.RemoteCockpitNotesPack]()
    titlesChanged = False
    for selectedPack in selectedPacks:
        pack = remoteService.getRemoteCockpitNotesPack(selectedPack["id"])
        if pack is None or not pack.is_online():
            loggingService.warning(f"Cockpit notes pack {selectedPack['id']} ({selectedPack['title']}) is not available")
            scanResult.unavailableCockpitNotesPacks.append(selectedPack)
            continue
        if pack.title() != selectedPack["title"]:
            selectedPack["title"] = pack.title()
            titlesChanged = True
        if pack.game() not in installedGames:
            scanResult.skippedCockpitNotesPacks.append(pack)
            continue
        loadedPacks.append(pack)
    if titlesChanged:
        setCockpitNotesPacks(selectedPacks)

    #for each aircraft, the note of the first pack providing one
    selectedNotes = dict[tuple[str, str], tuple[remoteService.RemoteCockpitNote, remoteService.RemoteCockpitNotesPack]]()
    for pack in loadedPacks:
        for note in pack.notes():
            selectedNotes.setdefault((note.game(), note.aircraft_code().lower()), (note, pack))

    #compare with the installed notes (aircraft not covered by any pack are left untouched)
    localNotesPerGame = dict[str, dict[str, dict]]()
    for (game, aircraft), (note, pack) in selectedNotes.items():
        if game not in localNotesPerGame:
            localNotesPerGame[game] = {localNote["aircraft"].lower(): localNote for localNote in localService.getCustomPhotosList(game)}
        localNote = localNotesPerGame[game].get(aircraft)
        if localNote is None:
            scanResult.toBeUpdatedCockpitNotes.append(CockpitNoteUpdate(note, pack, note.aircraft_code()))
        elif localNote["md5"] != note.md5():
            scanResult.toBeUpdatedCockpitNotes.append(CockpitNoteUpdate(note, pack, localNote["aircraft"]))

def scanAll():
    #check conf is proper: configured games must have a valid path, and at least one game must be installed
    installedGames = getInstalledGames()
    for game in GAMES.keys():
        if isGameConfigured(game) and game not in installedGames:
            MessageBrocker.emitConsoleMessage(f"!!! INVALID {GAMES[game]['label']} path !!!\nPlease modify the path from the parameters panel\nThis path should point to the game root folder containing the 'bin' and 'data' folders")
    if len(installedGames) == 0:
        MessageBrocker.emitConsoleMessage("SCAN Cancelled")
        return None


    MessageBrocker.emitConsoleMessage("SCAN BEGINS...")
    MessageBrocker.emitProgress(0) #TEMP PROGRESS
    
    try:
        scanResult = scanSkins()
        if customPhotoSyncIsActive():
            scanCustomPhotos(scanResult)
    finally:
        #also keeps the hashes computed before an error
        localService.save_file_md5_cache()
    MessageBrocker.emitProgress(1.0) #TEMP PROGRESS
    MessageBrocker.emitConsoleMessage("SCAN FINISHED")
    return scanResult