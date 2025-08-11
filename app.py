from flask import Flask, render_template, redirect, request
import flask_apscheduler
import json
import atexit
import scan_net
import msgpack
import waitress
import os

names = {}
serverlist = []

if not os.path.exists("nwvr.bin"):
    with open("nwvr.bin", "wb") as file:
        msgpack.pack({
            "names": {},
            "serverlist": [],
            "deviceData": {
                "ips": {},
                "scan": {}
            }
        }, file)

with open("nwvr.bin", "rb+") as file:
    loaded = msgpack.unpack(file, raw=False)
    names = loaded["names"]
    serverlist = loaded["serverlist"]
    scan_net.load_data(loaded["deviceData"])

def saveFile():
    toStore = {
        "names": names,
        "serverlist": serverlist,
        "deviceData": scan_net.raw_data()
    }
    with open("nwvr.bin", "wb") as file:
        msgpack.pack(toStore, file)

def shutdown():
    scan_net.stop_zc()

atexit.register(shutdown)

app = Flask(__name__)
sc = flask_apscheduler.APScheduler()

def immediate():
    scan_net.start_zc()
    scan_net.scan_network_registered_hosts()
@sc.task('interval', id='5m', minutes=5)
def fm():
    scan_net.scan_network_registered_hosts()
    saveFile()

@app.route("/api/scan.json")
def api_scan_json():
    raw = scan_net.latest_ips()
    for j in raw.keys():
        i = raw[j]
        if i["name"] in names.keys():
            raw[j]["meta"]["secondary_name"] = j
            raw[j]["name"] = names[i["name"]]
    return json.dumps(raw)

@app.route("/api/serverlist.json")
def api_serverlist_json():
    return json.dumps(serverlist)

@app.route("/api/set_name/<ip>/<newname>")
def api_set_name(ip, newname):
    names[scan_net.latest_ips()[ip]["name"]] = newname
    saveFile()
    return "ok"

@app.route("/api/toggle_server/<server>")
def api_toggle_server(server):
    if server in serverlist:
        serverlist.remove(server)
    else:
        serverlist.append(server)
    saveFile()
    return "ok"

@app.route("/")
def index():
    return render_template("index.html") 

if __name__ == "__main__":
    sc.add_job(id="immediate", func=immediate)
    sc.init_app(app)
    sc.start()
    #app.run(debug=False)
    waitress.serve(app, host='0.0.0.0', port=80)