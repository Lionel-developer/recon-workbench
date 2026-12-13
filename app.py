# Standard library
import sqlite3
from contextlib import asynccontextmanager
from ipaddress import ip_address
from json import JSONDecodeError
from pathlib import Path

# Third-party dependencies
from defusedxml.ElementTree import fromstring, ParseError
from defusedxml.common import DefusedXmlException
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi import Path as ApiPath
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles

# Local modules
from comparison import compare_addresses
from storage import init_db, save_scan, list_scans, get_scan

@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(init_db)
    yield
app = FastAPI(lifespan=lifespan)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)

@app.get("/api/health")
def health():
    return {"status": "ok"}

MAX_SCAN_BYTES = 1024 * 1024

def extract_open_ports(host):
    ports = []
    for port in host.findall("ports/port"):
        try:
            number = int(port.get("portid", ""))
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="A port has an invalid port number."
            )
        if not 0 <= number <= 65535:
            raise HTTPException(
                status_code=400,
                detail="Invalid port number detected. Must be between 0 and 65535."
            )
        protocol = port.get("protocol")
        if protocol not in ("tcp", "udp", "sctp"):
            raise HTTPException(
                status_code=400,
                detail="Unsupported port protocol detected."
            )
        state = port.find("state")
        if state is None or not state.get("state"):
            raise HTTPException(
                status_code=400,
                detail="A port has no state."
            )
        if state.get("state") != "open":
            continue
        service = port.find("service")
        details = service.attrib if service is not None else {}
        
        ports.append({
            "port": number,
            "protocol": protocol,
            "service": details.get("name") or "unknown",
            "product": details.get("product", ""),
            "version": details.get("version", ""),
        })
    return ports

def extract_hosts(root):
    hosts = []
    for host in root.findall("host"):
        addresses = []
        for address in host.findall("address"):
            address_type = address.get("addrtype")
            
            if address_type not in ("ipv4", "ipv6"):
                continue
            try:
                parsed = ip_address(address.get("addr", ""))
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail= "A host contains an invalid IP address."
                )
            if address_type != f"ipv{parsed.version}":
                raise HTTPException(
                    status_code=400,
                    detail="An IP address has the wrong address type."
                )
            addresses.append(str(parsed))
        if not addresses:
            raise HTTPException(
                status_code=400,
                detail="A host has no IP addresses."
            )
        status = host.find("status")
        hosts.append({
            "addresses": addresses,
            "status": (
                status.get("state", "unknown")
                if status is not None else "unknown"
            ),
            "ports": extract_open_ports(host)
        })
    return hosts

@app.post("/api/scans", status_code=201)
async def import_scan(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_SCAN_BYTES:
            raise HTTPException(
                status_code=413,
                detail="File exceeds maximum allowed size of 1MiB."
            )
            
        body.extend(chunk)
    if not body:
        raise HTTPException(
            status_code=400,
            detail="The file is empty"
        )
    try:
        root = fromstring(bytes(body),
                          forbid_dtd=False,
                          forbid_entities=True,
                          forbid_external=True)
    except DefusedXmlException:
        raise HTTPException(
            status_code=400,
            detail="Blocked XML feature."
        )
    except ParseError:
        raise HTTPException(
            status_code=400,
            detail="Malformed XML."
        )
    if root.tag != "nmaprun" or root.get("scanner") != "nmap":
        raise HTTPException(
            status_code=400,
            detail="Expected an Nmap XML file."
        )
    hosts = extract_hosts(root)
    try:
        scan_id = await run_in_threadpool(save_scan, hosts)
    except sqlite3.Error as error:
        raise HTTPException(
            status_code=503,
            detail="The scan could not be saved. Try again"
        ) from error
        
    return {
        "status": "saved",
        "scan_id": scan_id,
        "received_bytes": len(body),
        "host_count": len(hosts),
        "hosts": hosts
    }
@app.get("/api/scans")
async def get_scans(
    limit:int=Query(default=20, ge=1, le=100)
    ):
    try:
        scans = await run_in_threadpool(list_scans, limit)
    except sqlite3.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Saved scans could not be loaded. Try again."
        ) from error
    return{
            "scans":scans,
            "returned": len(scans)
        }
    
@app.get("/api/scans/{scan_id}")
async def get_scan_details(
    scan_id: int = ApiPath(ge=1, le=2**63 - 1)
):
    try:
        scan = await run_in_threadpool(get_scan, scan_id)

    except sqlite3.Error as error:
        raise HTTPException(
            status_code=503,
            detail="The saved scan could not be loaded."
        ) from error

    except JSONDecodeError as error:
        raise HTTPException(
            status_code=500,
            detail="The saved scan contains unreadable data."
        ) from error

    if scan is None:
        raise HTTPException(
            status_code=404,
            detail="Scan not found."
        )

    return scan
@app.get("/api/compare")
async def compare_scans(
    
    previous_id: int = Query(ge=1, le=2**63 - 1),
    current_id: int = Query(ge=1, le=2**63 - 1)
):
    if previous_id == current_id:
        raise HTTPException(
            status_code=400,
            detail="Choose two different scans."
        )
    try:
        previous_scan = await run_in_threadpool(
            get_scan, previous_id
        )
        current_scan = await run_in_threadpool(
            get_scan, current_id
        )
    except sqlite3.Error as error:
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve saved scans."
        ) from error
    except JSONDecodeError as error:
        raise HTTPException(
            status_code=500,
            detail="A saved scan contains unreadable data."
        ) from error
    if previous_scan is None or current_scan is None:
        raise HTTPException(
            status_code=404,
            detail="One or both scans were not found."
        )
    differences = compare_addresses(
        previous_scan["hosts"],
        current_scan["hosts"]
    )

    return {
        "previous_id": previous_id,
        "current_id": current_id,
        "addresses": differences
    }