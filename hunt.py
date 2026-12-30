import os, time, sys
import oci

config = {
    "user": os.environ["OCI_USER"],
    "fingerprint": os.environ["OCI_FINGERPRINT"],
    "tenancy": os.environ["OCI_TENANCY"],
    "region": os.environ["OCI_REGION"],
    "key_content": os.environ["OCI_PRIVATE_KEY"],
}

compute = oci.core.ComputeClient(config)
network = oci.core.VirtualNetworkClient(config)
identity = oci.identity.IdentityClient(config)

TENANCY = config["tenancy"]
SUBNET = os.environ["OCI_SUBNET"]
SSH_KEY = os.environ["SSH_PUBLIC_KEY"]
SHAPE = "VM.Standard.A1.Flex"
NAME = "hr-mailer"

# Pehle check karo server pehle se bana to nahi hai
existing = compute.list_instances(compartment_id=TENANCY).data
for inst in existing:
    if inst.display_name == NAME and inst.lifecycle_state not in ("TERMINATED", "TERMINATING"):
        print("Server pehle se bana hua hai:", inst.id, inst.lifecycle_state)
        sys.exit(0)

# Availability Domain nikalo
ads = identity.list_availability_domains(compartment_id=TENANCY).data
ad_name = ads[0].name
print("AD:", ad_name)

# Ubuntu 24.04 ki latest image nikalo
images = compute.list_images(
    compartment_id=TENANCY,
    operating_system="Canonical Ubuntu",
    operating_system_version="24.04",
    shape=SHAPE,
    sort_by="TIMECREATED",
    sort_order="DESC",
).data
if not images:
    print("Ubuntu image nahi mili")
    sys.exit(1)
image_id = images[0].id
print("Image:", images[0].display_name)

details = oci.core.models.LaunchInstanceDetails(
    compartment_id=TENANCY,
    availability_domain=ad_name,
    display_name=NAME,
    shape=SHAPE,
    shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
        ocpus=1,
        memory_in_gbs=6,
    ),
    source_details=oci.core.models.InstanceSourceViaImageDetails(
        source_type="image",
        image_id=image_id,
        boot_volume_size_in_gbs=50,
    ),
    create_vnic_details=oci.core.models.CreateVnicDetails(
        subnet_id=SUBNET,
        assign_public_ip=True,
    ),
    metadata={"ssh_authorized_keys": SSH_KEY},
)

for attempt in range(1, 5):
    try:
        print(f"Try {attempt}: server banane ki koshish...")
        resp = compute.launch_instance(details)
        print("🎉 SERVER BAN GAYA!")
        print("Instance ID:", resp.data.id)
        print("State:", resp.data.lifecycle_state)
        sys.exit(0)
    except oci.exceptions.ServiceError as e:
        print("Error:", e.status, e.code, e.message)
        if "capacity" in (e.message or "").lower() or e.status == 429:
            print("Capacity full hai, thodi der baad phir try karenge")
            time.sleep(45)
        else:
            print("Ye capacity wali error nahi hai, ruk rahe hain")
            sys.exit(1)

print("Is round me nahi mila, agla round khud chalega")
