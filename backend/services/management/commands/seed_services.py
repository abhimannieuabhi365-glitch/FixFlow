
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from services.models import ServiceCategory, Service


SERVICE_CATALOGUE = [
    {
        "name": "Electrical Services",
        "slug": "electrical-services",
        "description": "Electrical installation, maintenance and repair.",
        "services": [
            "Fan Installation and Repair",
            "Switch and Socket Repair",
            "Wiring and Rewiring",
            "MCB and Circuit Breaker Repair",
            "Lighting Installation",
            "Inverter Installation and Repair",
            "Electrical Fault Diagnosis",
        ],
    },
    {
        "name": "Plumbing Services",
        "slug": "plumbing-services",
        "description": "Plumbing installation, maintenance and repair.",
        "services": [
            "Tap and Faucet Repair",
            "Pipe Leakage Repair",
            "Bathroom Plumbing",
            "Drain Blockage Removal",
            "Water Tank Cleaning",
            "Water Motor and Pump Repair",
            "Washbasin and Sink Installation",
            "Toilet Repair and Installation",
        ],
    },
    {
        "name": "Air Conditioning Services",
        "slug": "air-conditioning-services",
        "description": "Air conditioner installation, servicing and repair.",
        "services": [
            "AC Installation",
            "AC Uninstallation",
            "AC General Servicing",
            "AC Gas Refilling",
            "AC Cooling Problem Diagnosis",
            "AC Water Leakage Repair",
            "AC Compressor Repair",
        ],
    },
    {
        "name": "Home Appliance Repair",
        "slug": "home-appliance-repair",
        "description": "Repair and maintenance of household appliances.",
        "services": [
            "Washing Machine Repair",
            "Refrigerator Repair",
            "Microwave Oven Repair",
            "Dishwasher Repair",
            "Water Purifier Repair",
            "Induction Stove Repair",
            "Mixer Grinder Repair",
        ],
    },
    {
        "name": "Civil and Home Repair",
        "slug": "civil-and-home-repair",
        "description": "Minor civil, structural and household repairs.",
        "services": [
            "Tile Replacement",
            "Wall Plastering",
            "Ceiling Repair",
            "Minor Masonry Work",
            "Bathroom Renovation",
            "Kitchen Repair",
            "Waterproofing",
        ],
    },
    {
        "name": "Computer and Laptop Services",
        "slug": "computer-and-laptop-services",
        "description": "Computer hardware, software and maintenance services.",
        "services": [
            "Laptop Hardware Repair",
            "Desktop Computer Repair",
            "Operating System Installation",
            "Software Troubleshooting",
            "RAM and SSD Upgrades",
            "Data Backup and Recovery",
            "Computer Cleaning and Maintenance",
        ],
    },
    {
        "name": "CCTV and Security Services",
        "slug": "cctv-and-security-services",
        "description": "Installation and maintenance of security systems.",
        "services": [
            "CCTV Installation",
            "CCTV Troubleshooting",
            "Camera Replacement",
            "DVR and NVR Configuration",
            "Video Doorbell Installation",
            "Smart Lock Installation",
        ],
    },
    {
        "name": "Cleaning Services",
        "slug": "cleaning-services",
        "description": "Residential cleaning and deep-cleaning services.",
        "services": [
            "Full Home Cleaning",
            "Bathroom Deep Cleaning",
            "Kitchen Deep Cleaning",
            "Sofa Cleaning",
            "Carpet Cleaning",
            "Water Tank Cleaning",
        ],
    },
    {
        "name": "Pest Control Services",
        "slug": "pest-control-services",
        "description": "Inspection and treatment for common household pests.",
        "services": [
            "Termite Control",
            "Cockroach Control",
            "Ant Control",
            "Mosquito Control",
            "Rodent Control",
            "General Pest Inspection",
        ],
    },
    {
        "name": "Networking and Smart Home Services",
        "slug": "networking-and-smart-home-services",
        "description": "Home networking and smart device installation.",
        "services": [
            "Wi-Fi Router Installation",
            "Network Troubleshooting",
            "LAN Cable Installation",
            "Smart Home Device Setup",
            "Smart Lighting Installation",
            "Network Configuration",
        ],
    },
]


class Command(BaseCommand):
    help = "Populate FixFlow with its initial service categories and services."

    def handle(self, *args, **options):
        category_count = 0
        service_count = 0

        for category_data in SERVICE_CATALOGUE:
            category, created = ServiceCategory.objects.update_or_create(
                slug=category_data["slug"],
                defaults={
                    "name": category_data["name"],
                    "description": category_data["description"],
                    "is_active": True,
                },
            )

            if created:
                category_count += 1

            for service_name in category_data["services"]:
                service_slug = (
                    f"{category_data['slug']}-{slugify(service_name)}"
                )

                _, created = Service.objects.update_or_create(
                    category=category,
                    slug=service_slug,
                    defaults={
                        "name": service_name,
                        "description": (
                            f"{service_name} under "
                            f"{category_data['name']}."
                        ),
                        "is_active": True,
                    },
                )

                if created:
                    service_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Service catalogue populated successfully!"
            )
        )

        self.stdout.write(
            f"New categories created: {category_count}"
        )

        self.stdout.write(
            f"New services created: {service_count}"
        )

        self.stdout.write(
            f"Total categories: {ServiceCategory.objects.count()}"
        )

        self.stdout.write(
            f"Total services: {Service.objects.count()}"
        )
