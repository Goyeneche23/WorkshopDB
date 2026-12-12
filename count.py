import xml.etree.ElementTree as ET
from collections import Counter

# Parse  whole XML file and get  root element <ProfileEnvelop>
root  = ET.parse("data/anonymizedCIMXL7-56.xml").getroot()

count = Counter(child.tag.split("}")[1] for child in root )

# Print every type with its count most frequent first
for type, n in count.most_common():
    print(f"{type:25} {n}")

print("Total:", sum(count.values()))