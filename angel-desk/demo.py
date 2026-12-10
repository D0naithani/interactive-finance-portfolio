"""Fictional seed data. All addresses use the reserved .example domain."""
def investor(name, slug, ref, weight):
    return dict(name=name, email=f"{slug}@investors.example", ref=ref, weight=weight)


def deal(id, name, founder, stage, amount, investors, bank, docs):
    return dict(id=id, name=name, founder=founder, email=f"founder@{id}.example",
                stage=stage, amount=amount * 100, investors=investors,
                bank=[dict(ref=ref, cents=dollars * 100) for ref, dollars in bank],
                docs=[dict(id=i, name=name, status=status) for i, (name, status) in enumerate(docs)],
                closed=False, drafts={}, activity=[])


def seed():
    return [
        deal("nacre", "Nacre Systems", "Maya Chen", "Seed", 125000, [
            investor("Dune Alder Capital", "dune-alder", "NAC-101", 6),
            investor("Theo Brooks", "theo", "NAC-102", 3),
            investor("Lina Shah", "lina", "NAC-103", 1)
        ], [("NAC-101", 75000), ("NAC-102", 35000)], [
            ("Executed SAFE", "Signature pending"),
            ("Board consent", "Missing"),
            ("Closing memo", "Complete")
        ]),
        deal("tandem", "Tandem Grid", "Leah Moss", "Pre-seed", 60000, [
            investor("Dune Alder Capital", "dune-alder", "TAN-201", 1),
            investor("Samira Osei", "samira", "TAN-202", 1)
        ], [("TAN-201", 30000), ("TAN-202", 30000)], [
            ("Signed subscription agreement", "Complete"), ("Closing memo", "Complete")
        ]),
        deal("ember", "Ember Relay", "Evan Park", "Series A", 90000, [
            investor("Hearth Lab Ventures", "hearth-lab", "EMB-301", 2),
            investor("Dune Alder Capital", "dune-alder", "EMB-302", 1)
        ], [("EMB-301", 60000), ("EMB-302", 30000)], [
            ("Purchase agreement", "Signature pending"), ("Closing memo", "Complete")
        ])
    ]
