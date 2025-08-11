import socket as sock
import threading
from zeroconf import Zeroconf, ServiceBrowser
from pythonping import ping
import time
import random
sock.setdefaulttimeout(1)

id_ip_lookup = {}
name_id_lookup = {}
scan = {}
scan_res = {}
ips = {}
lock = threading.Lock()
nah = False
zeroconf = None
netscanning = False

def load_data(data):
    global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, zeroconf, netscanning
    ips = data["ips"]
    scan = data["scan"]

def raw_data():
    ipl = ips.copy()
    scanl = scan.copy()
    offlineips = {}
    offlinescan = {}
    for key in ipl.keys():
        value = ipl[key].copy()
        value["status"] = "inactive"
        offlineips[key] = value
    for key in scanl.keys():
        value = scanl[key].copy()
        value["status"] = "unknown"
        offlinescan[key] = value
    return {
        "ips": offlineips,
        "scan": offlinescan
    }

class zeroconfDeviceScanner:
    def remove_service(self, zeroconf, type, name):
        global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, netscanning
        if nah: return
        #print(f"service gone: {name}")
        ip = name_id_lookup[name]
        del name_id_lookup[name]
        info = ips[ip]
        ips[ip] = {
            "name": info["name"],
            "status": "inactive",
            "method": "zeroconf",
            "meta": {
                    "time": int(time.time()),
                    "secondary_name": info["meta"]["secondary_name"]
                }
        }
    def add_service(self, zeroconf, type, name):
        global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, netscanning
        if nah: return
        #print(f"service found: {name}") 
        info = zeroconf.get_service_info(type, name)
        if info:
            #print(f" - server: {info.server}, port: {info.port}, addrs: {info.parsed_addresses()}")
            name_id_lookup[name] = info.parsed_addresses()[0]
            ips[info.parsed_addresses()[0]] = {
                "name": info.server,
                "status": "active",
                "method": "zeroconf",
                "meta": {
                    "time": int(time.time()),
                    "secondary_name": info.parsed_addresses()[0]
                }
            }
    def update_service(self, zeroconf, type, name):
        pass
        #print(f"service changed: {name}")

class zeroconfTypeScanner:
    def __init__(self, zc):
        self.zc = zc
        self.svc = {}
    def remove_service(self, zeroconf, type, name):
        if name in self.svc:
            self.svc[name].cancel()
            del self.svc[name]
    def add_service(self, zeroconf, type, name):
        if name not in self.svc:
            self.svc[name] = ServiceBrowser(self.zc, name, zeroconfDeviceScanner())
    def update_service(self, zeroconf, type, name):
        pass

def latest_ips():
    global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, zeroconf, netscanning
    return scan | ips

def start_zc():
    global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, zeroconf, netscanning
    zeroconf = Zeroconf()
    type_listener = zeroconfTypeScanner(zeroconf)
    browser = ServiceBrowser(zeroconf, "_services._dns-sd._udp.local.", type_listener)
    return
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        print("turning off browsers")
        global nah
        nah = False
        zeroconf.close()
def stop_zc():
    global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, zeroconf, netscanning
    nah = False
    zeroconf.close()


def scan_network_registered_hosts():
    global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, zeroconf, netscanning
    if netscanning: return
    netscanning = True
    scan_res = {}
    to_scan_total = []
    to_scan_chunks = []
    threads = []
    for i in range(1,255):
        to_scan_total.append(f"192.168.1.{i}")

    for i in range(0, len(to_scan_total), 5):
        to_scan_chunks.append(to_scan_total[i:i + 5])
    for i in to_scan_chunks:
        thread = threading.Thread(target=scanner_worker, args=[i])
        threads.append(thread)
        thread.start()
    for thread in threads:
        thread.join()
    scan = scan_res
    netscanning = False
    
def makeUUID(ip):
    id = random.randint(1000000000, 9999999999)
    id_ip_lookup[id] = ip
    return id

def scanner_worker(todo):
    global id_ip_lookup, name_id_lookup, scan, scan_res, ips, lock, nah, zeroconf, netscanning
    for cur in todo:
        try:
            host = sock.gethostbyaddr(cur)[0]
            with lock:
                scan_res[cur] = {
                    "name": host,
                    "status": "online",
                    "method": "ip_scan",
                    "meta": {
                        "time": int(time.time()),
                        "did_resolve_host": True,
                        "secondary_name": cur
                    }
                }
        except:
            if ping(target=cur, timeout=1, count=1).success():
                with lock:
                    scan_res[cur] = {
                    "name": cur,
                    "status": "online",
                    "method": "ip_scan",
                    "meta": {
                        "time": int(time.time()),
                        "did_resolve_host": False
                    }}
            else:
                if cur in scan_res:
                    scan_res[cur] = {
                        "name": cur,
                        "status": "offline",
                        "method": "ip_scan",
                        "meta": {
                            "time": int(time.time())
                        }
                    }
#scan_network_registered_hosts()
#start_zc()
#print(latest_ips())