import threading
from tkinter import ttk
import tkinter as tk
from tkinter import messagebox
import webbrowser

import Services.loggingService as loggingService
import Services.synchronizerService as SynchronizerService
import Services.scannerService as ScannerService
from Services.messageBrocker import MessageBrocker
from Services.configurationService import configurationFileExists, detectPathsOfNewGames, migrateCockpitNotesMode
from Services.filesService import getRessourcePath, getIconPath, cleanTemporaryFolder

from GUI.collectionsPanel import CollectionsPanel
from GUI.parametersPanel import ParametersPanel
from GUI.consolePanel import ConsolePanel
from GUI.actionsPanel import ActionPanel
from GUI.progressBar import ProgressBar
from GUI.Components.clickableIcon import CliquableIcon
from GUI.firstLaunchGUI import runFirstLaunchGUI
from GUI.customTheme import apply_theme


class MainGUI:
    
    def __init__(self, root):

        self.root = root

        self.root.iconbitmap(getRessourcePath("hsd.ico"))

        # Apply custom dark theme
        apply_theme(self.root)
        
        self.root.title("Haluter's Skin Downloader")
        self.root.geometry("850x600")
        
        # 1 - UPPER FRAME
        top_main_frame = tk.Frame(self.root)
        top_main_frame.pack(side="top", fill="both")
        # 1.1 - left upper frame
        left_upper_frame = tk.Frame(top_main_frame)
        left_upper_frame.pack(side="left", fill="both")

        self.collectionsPanel = CollectionsPanel(
            left_upper_frame,
            on_loading_start=self.on_collections_loading_start,
            on_loading_complete=self.on_collections_loading_completed,
            on_collections_change=self.on_collections_change
        )

        # 1.2 - right upper frame
        right_upper_frame = tk.Frame(top_main_frame)
        right_upper_frame.pack(side="right", fill="both", expand=True)
                
        self.parametersPanel = ParametersPanel(right_upper_frame, on_parameters_change=self.on_parameters_change)

        # 2 - BOTTOM FRAME
        #2.1 info bar
        info_bar = tk.Frame(self.root)
        info_bar.pack(fill="both")

        info_bar.grid_columnconfigure(0, weight=0)  # Left column
        info_bar.grid_columnconfigure(1, weight=1)  # Middle colum, takes all possible width
        info_bar.grid_columnconfigure(2, weight=0)  # Right
        info_bar.grid_rowconfigure(0)
        
        self.irreIcon = CliquableIcon(
            info_bar, 
            icon_path=getIconPath("irre-logo-32.png"),
            onClick=open_link_IRREWelcome,
            opacityFactor=0,
            onMouseOverOpacityFactor=255
        )
        self.progressBar = ProgressBar(info_bar)

        self.helpIcon = CliquableIcon(
            info_bar, 
            icon_path=getIconPath("help-32.png"), 
            tooltip_text="Online HSD documentation", 
            onClick=open_link_HSDDocumentation
        )
        
        self.irreIcon.grid(column=0, row=0, padx=5, pady=2)
        self.progressBar.grid(column=1, row=0, padx=5, pady=5)
        self.helpIcon.grid(column=2, row=0, padx=5, pady=2)
        
        bottom_main_frame = tk.Frame(self.root)
        bottom_main_frame.pack(side="bottom", fill="both", expand=True)

        self.consolePanel = ConsolePanel(bottom_main_frame)

        self.actionPanel = ActionPanel(bottom_main_frame, scanCommand = self.start_scan_async, syncCommand=self.start_synchronization_async)

        #OTHER STORED INFORMATION
        self.currentScanResult: SynchronizerService.ScanResult = None
        self.pendingProcessing= False

        #Once all components are declared, we can load the data
        #for the moment, only the collections are loaded
        self.root.after(0, self.collectionsPanel.loadCollections_async)

    #COMPONENTS LISTENERS
    def on_collections_loading_start(self):
        self.lock_components_actions()
        MessageBrocker.emitConsoleMessage("Please wait, collections are loading...")

    def on_collections_loading_completed(self):
        self.unlock_components_actions()
        MessageBrocker.emitConsoleMessage("Collections loaded.")
        self.root.after(0, self.start_scan_async) #immediatly launch a scan after the modification

    def on_collections_change(self):
        self.root.after(0, self.start_scan_async) #immediatly launch a scan after the modification
    
    def on_parameters_change(self):
        self.root.after(0, self.start_scan_async) #immediatly launch a scan after the modification

    #MANAGE COMPONENTS ACTIONS
    def lock_components_actions(self):
        #collections panel
        self.collectionsPanel.lock_actions()
        #parameters panel
        self.parametersPanel.lock_actions()
        #Action panel
        self.actionPanel.lockScanButton()
        self.actionPanel.lockSyncButton()

    def unlock_components_actions(self):
        #collections panel
        self.collectionsPanel.unlock_actions()
        #parameters panel
        self.parametersPanel.unlock_actions()
        #Action panel
        self.actionPanel.unlockScanButton() #Scan button is always available
        if self.currentScanResult is None: #no scan performed
            self.actionPanel.lockSyncButton()
        elif self.currentScanResult.IsSyncUpToDate(): #scan reveal no update needed
            self.actionPanel.lockSyncButton()
        else: #otherwise we have a scan, and an sync to do
            self.actionPanel.unlockSyncButton()
    
    #SCAN RESULT DISPLAY
    def cleanScanResult(self):
        self.currentScanResult = None
        self.consolePanel.clearPanel()

    def displayScanResult(self):
        #Display the scan result in the console
        if self.currentScanResult is not None:
            self.consolePanel.addLine(self.currentScanResult.toString())

    #MAIN SCAN AND SYNC PROCESSES
    def start_scan(self):
        self.cleanScanResult()
        self.lock_components_actions()

        try:
            self.currentScanResult = ScannerService.scanAll()
            self.displayScanResult()
        except Exception as e:
            loggingService.error(e)
            MessageBrocker.emitConsoleMessage("SCAN ERROR (see log file for further details)")
            MessageBrocker.emitProgress(0)

        
        self.unlock_components_actions()

    def start_scan_async(self):
        threading.Thread(target=self.start_scan).start()
    
    def start_synchronization(self):
        if self.currentScanResult is None:
            loggingService.error("Sync launched with no scan result")
            return
        
        self.lock_components_actions()
        try:
            SynchronizerService.updateAll(self.currentScanResult)
        except Exception as e:
            loggingService.error(e)
            MessageBrocker.emitConsoleMessage("<red>SYNC ERROR (see log file for further details)</red>")
            MessageBrocker.emitProgress(0)
        finally:
            #the current scan is no more relevant, even after a partial sync
            self.currentScanResult = None
            self.unlock_components_actions()

    def start_synchronization_async(self):
        threading.Thread(target=self.start_synchronization).start()
#TOOLS

def open_link(link: str):
    webbrowser.open(link)

def open_link_HSDDocumentation():
    open_link("https://hsd-online.net")

def open_link_IRREWelcome():
    open_link("https://www.lesirreductibles.com")

#MAIN RUN
def runMainGUI():

    #make sure the temporary folder is clean
    cleanTemporaryFolder()

    #check conf file is generated
    if not configurationFileExists():
        runFirstLaunchGUI()
    #games supported after the configuration file was generated (e.g. IL-2 Korea): detect their path once
    detectPathsOfNewGames()
    #cockpit notes now come from HSD packs: the previously selected cockpit notes are not synchronized anymore
    hadCockpitNotes = migrateCockpitNotesMode()

    root = tk.Tk()
    mainGUI = MainGUI(root)

    if hadCockpitNotes:
        root.after(500, lambda: messagebox.showinfo(
            "Cockpit notes",
            "Cockpit notes are now provided as packs published on HSD.\n\n"
            "Your previous cockpit notes selection has been reset: use the \"Cockpit notes...\" button "
            "of the parameters to choose the packs to synchronize. You can combine several packs, by priority order.",
            parent=root
        ))

    root.mainloop()