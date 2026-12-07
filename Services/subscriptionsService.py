import json
import requests

import Services.loggingService as loggingService
from Services.filesService import fileExists, REQUEST_TIMEOUT
from Services.remoteService import RemoteSkin
from Services.messageBrocker import MessageBrocker

# Path to the subscription file
subscription_file = 'HSDSync-subscriptions.json'

browser_collection_URL = "https://hsd-online.net/collections/[collection_id]"

# Function to load or create the subsscription file
def load_subscription_file():
    # Check if the file exists
    if not fileExists(subscription_file):
        # If the file doesn't exist, create it with the default values
        save_subscription_file()
    else:
        # If the file exists, load it
        with open(subscription_file, 'r') as f:
            try:
                global subscription_list
                raw_subscription_list = json.load(f)
                for raw_sub in raw_subscription_list:
                    subscription_list.append(SubscribedCollection(raw_sub["collectionURL"], raw_sub["active"]))
                return subscription_list
            except Exception as e:
                raise e
            
def save_subscription_file():
    with open(subscription_file, 'w') as f:
        json.dump([sub.toJson() for sub in subscription_list], f, indent=4)            

class SubscribedCollection:
    def __init__(self, collectionURL: str, active: bool = True):
        self.collectionURL = collectionURL
        self.browser_URL = collectionURL
        self.active = active

        self.id = None
        self.name = None
        self.description = None
        self.creator_name = None
        self.skins: list[RemoteSkin] = []
        self.size_in_b_unrestricted = 0
        self.size_in_b_restricted_only = 0

        #Automatically load data from URL on object creation
        try:
            self.loadDataFromURL()
        except requests.ConnectionError as e:
            MessageBrocker.emitConsoleMessage("Cannot load subscription, server is not responding")
            raise e
        except Exception as e:
            raise e

    def loadDataFromURL(self):
        response = requests.get(self.collectionURL, timeout=REQUEST_TIMEOUT)
        if response.status_code == 200:
            raw_json_data = response.json()
            
            #Mandatory data. Should raise exception is data is missing
            self.id = raw_json_data["id"]
            self.name = raw_json_data["name"]
            self.descrption = raw_json_data["description"]
            self.creator_name = raw_json_data["creator_name"]
            self.size_in_b_unrestricted = raw_json_data["size_in_b_unrestricted"]
            self.size_in_b_restricted_only = raw_json_data["size_in_b_restricted_only"]
            self.browser_URL = browser_collection_URL.replace("[collection_id]", str(self.id))

            for skin_json in raw_json_data.get("skins", []):
                self.skins.append(RemoteSkin(skin_json))
        elif response.status_code == 404:
            loggingService.error(f"Cannot find (404) subscription for URL {self.collectionURL}")
            self.name = "!! Dead link - to be removed !!"
        else:
            raise Exception (f"Cannot get collection data from URL {self.collectionURL}")
        
    def toJson(self):
        return{
            "collectionURL": self.collectionURL,
            "active": self.active
        }


subscription_list:list[SubscribedCollection] = []

def getAllSubcriptions() -> list[SubscribedCollection]:
    #Hack, reload untill it is not empty
    if len(subscription_list) == 0:
        load_subscription_file()
    
    return subscription_list

def getCollection(collection_id: int):
    for collection in getAllSubcriptions():
        if collection.id == collection_id:
            return collection
    return None

def getCollectionIndex(collection_id: int) -> int:
    for index, collection in enumerate(getAllSubcriptions()):
        if collection.id == collection_id:
            return index
    return -1

def importNewCollection(collectionURL: str):
    #Load the new collection
    new_collection = SubscribedCollection(collectionURL)
    #save it in the cache list
    global subscription_list
    #check collection is not already in the list
    if getCollection(new_collection.id) is not None:
        Warning(f"Cannot add the same collection twice (id ={new_collection.id})")
    else:
        subscription_list.append(new_collection)
        #save the file
        save_subscription_file()
    return new_collection

def removeCollection(collection_id):
    if getCollection(collection_id) is None:
        raise Exception(f"Cannot remove non existing collection with id {collection_id}")
    global subscription_list
    subscription_list = [sub for sub in subscription_list if sub.id != collection_id]
    save_subscription_file()

def changeSubscriptionActivation(collection_id, newActiveStatus: bool):
    subscription_index = getCollectionIndex(collection_id)
    if subscription_index == -1:
        Exception(f"Cannot find collection with id {collection_id}")
    subscription_list[subscription_index].active = newActiveStatus
    save_subscription_file()
    