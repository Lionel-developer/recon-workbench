
const button = document.querySelector("#check-health");
const output = document.querySelector("#status");
button.addEventListener("click", async () => {
    button.disabled = true;
    output.textContent = "Checking health...";
    try{
        const response = await fetch("/api/health");

        if (!response.ok){
            throw new Error(`HTTP ${response.status}`)
        }
        const data = await response.json();
        output.textContent = `Status: ${data.status}`;
    } catch (error) {
        output.textContent = `Request failed: ${error.message}`;
    }finally {
        button.disabled = false;
    }
});

const fileInput = document.querySelector("#scan-file");
const fileInfo = document.querySelector("#file-info");
const MAX_FILE_SIZE = 1024 * 1024; // 1 MiB

fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];
    if (!file){
        fileInfo.textContent = "No file selected.";
        return;
    }
    if (file.size === 0){
        fileInfo.textContent = "File is empty.";
        fileInput.value = "";
        return;
    }
    if (file.size > MAX_FILE_SIZE){
        fileInfo.textContent = "File is too large. Choose a file no larger than 1 MiB.";

        fileInput.value = "";
        return;
    }
    fileInfo.textContent = 
    `Selected: ${file.name} (${file.size} bytes)`;
});
const uploadButton = document.querySelector("#upload-scan");
const uploadStatus = document.querySelector("#upload-status");

uploadButton.addEventListener("click", async ()=> {
    const file = fileInput.files[0];
    if (!file){
        uploadStatus.textContent = "Choose an XML file first.";
        return;
    }

    resultsPanel.hidden = true;
    resultsBody.replaceChildren();
    uploadButton.disabled = true;
    uploadStatus.textContent = "Uploading scan...";
    try {
        const response = await fetch("/api/scans", {
            method: "POST",
            headers: {
                "Content-Type": "application/xml"
            },
            body: file
        });

        const data = await response.json();
        if (!response.ok){
            throw new Error(
                `HTTP ${response.status}: ${data.detail || "Upload rejected"}`
            );
        }
        uploadStatus.textContent = 
        `Host records: ${data.host_count}. Received ${data.received_bytes} bytes.`;
        renderResults(data.hosts);
    } catch (error) {
        uploadStatus.textContent = `Upload failed: ${error.message}`;
    } finally {
        uploadButton.disabled = false;
    }
})

const resultsPanel = document.querySelector("#results-panel");
const resultsBody =  document.querySelector("#results-body");

function renderResults(hosts){
    const fragment = document.createDocumentFragment();
    for (const host of hosts){
        const visiblePorts = 
        host.ports.length > 0 ? host.ports : [null];

    for (const port of visiblePorts){
        const row = document.createElement("tr");

        const product = [port?.product, port?.version]
        .filter(Boolean)
        .join(" ");

        const values = [
            host.addresses.join(", "),
            host.status,
            port?.port ?? "_",
            port?.protocol ?? "_",
            port?.service ?? "_",
            product || "_"
        ];
        for (const value of values){
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        }
        fragment.appendChild(row);
    }
    }
    resultsBody.replaceChildren(fragment);
    resultsPanel.hidden = false;
}

const loadHistoryButton = document.querySelector('#load-history');
const historySelect = document.querySelector("#saved-scans");
const historyStatus = document.querySelector('#history-status')

async function loadHistory(){
    loadHistoryButton.disabled=true;
    historySelect.disabled=true;
    historySelect.replaceChildren();
    historyStatus.textContent="Loading saved scans...";

    try {
        const response = await fetch("/api/scans?limit=20",{
            cache: "no-store"
        });
        const data = await response.json();

        if(!response.ok){
            throw new Error(
                `HTTP ${response.status}: ${data.detail || "History unavailable"}`
            );
        }

        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent=data.scans.length>0
        ? "Choose a saved scan"
        : "No saved scans";

        historySelect.appendChild(placeholder);
        for(const scan of data.scans){
            const option = document.createElement("option");
            const savedAt = new Date(scan.created_at).toLocaleString();

            option.value = String(scan.id);
            option.textContent = `#${scan.id} | Hosts: ${scan.host_count} | ${savedAt}`;
            historySelect.appendChild(option);
        }

        historySelect.disabled= data.scans.length===0;
        historyStatus.textContent=`Showing ${data.returned} saved scans.`;
    }catch(error){
        historyStatus.textContent=`Could not load history: ${error.message}`;
    }finally{
        loadHistoryButton.disabled=false;
    }
}
loadHistoryButton.addEventListener("click", loadHistory);

const openScanButton = document.querySelector("#open-scan");
async function openSavedScan(){
    const scanId = historySelect.value;

    if(!scanId){
        historyStatus.textContent="Choose a saved scan first";
        return;
    }
    if (uploadButton.disabled){
        historyStatus.textContent="Wait for the current operation to finish.";
        return;
    }
    openScanButton.disabled=true;
    loadHistoryButton.disabled=true;
    historySelect.disabled=true;
    uploadButton.disabled=true;

    resultsPanel.hidden=true;
    resultsBody.replaceChildren();
    historyStatus.textContent=`Opening scan #${scanId}...`;

    try{
        const response = await fetch(
            `/api/scans/${encodeURIComponent(scanId)}`,
            {cache: "no-store"}
        );

        const data = await response.json();

        if(!response.ok){
            throw new Error(
                `HTTP ${response.status}:${data.detail || "Could not open scan"}`
            );

        }
        renderResults(data.hosts);

        historyStatus.textContent = `Opened scan #${data.id}. Host records: ${data.host_count}.`;
        uploadStatus.textContent=`Viewing saved scan #${data.id}.`;
    }catch(error){
        historyStatus.textContent=`Could not open scan ${error.message}`;
    }finally{
        openScanButton.disabled=false;
        loadHistoryButton.disabled=false;
        historySelect.disabled=false;
        uploadButton.disabled=false;
    }
}
openScanButton.addEventListener("click", openSavedScan)

const previousScan = document.querySelector("#previous-scan")
const currentScan = document.querySelector("#current-scan");
const compareButton = document.querySelector("#compare-scans");
const comparisonStatus = document.querySelector("#comparison-status")
const comparisonResults = document.querySelector("#comparison-results");


const addedAddresses = document.querySelector("#added-addresses")
const removedAddresses = document.querySelector("#removed-addresses");
const unchangedAddresses = document.querySelector("#unchanged-addresses");