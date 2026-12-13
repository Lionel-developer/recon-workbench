def extract_addresses(hosts):
    addresses = set()

    for host in hosts:
        for address in host["addresses"]:
            addresses.add(address)

    return addresses

def compare_addresses(previous_hosts, current_hosts):
    previous = extract_addresses(previous_hosts)
    current = extract_addresses(current_hosts)

    return {
        "added": sorted(current - previous),
        "removed": sorted(previous - current),
        "unchanged": sorted(previous & current)
    }

if __name__ == "__main__":
    previous_hosts = [
        {"addresses": ["192.0.2.10"]},
        {"addresses": ["192.0.2.20"]}
    ]
    current_hosts = [
        {"addresses": ["192.0.2.10"]},
        {"addresses": ["192.0.2.30"]}

    ]
    result = compare_addresses(previous_hosts, current_hosts)
    
    print(result)
    
