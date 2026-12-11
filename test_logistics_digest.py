from logistics_digest import DigestRequest, ProofOfDelivery, ShipmentEvent, ShipmentException, compose_digest


def test_delivered_shipments_do_not_keep_an_exception_open() -> None:
    request = DigestRequest(
        subscriber="ops@example.com",
        events=[ShipmentEvent("S-101", "delivered", "2026-09-15T06:00:00Z")],
        proofs=[ProofOfDelivery("S-101", "signed-receipt.pdf", "2026-09-15T06:02:00Z")],
        exceptions=[
            ShipmentException("S-101", "late scan"),
            ShipmentException("S-202", "address review"),
        ],
    )

    subject, html = compose_digest(request)

    assert subject == "Logistics digest: 1 open exception(s)"
    assert "S-202</b>: address review" in html
    assert "S-101</b>: late scan" not in html
    assert "S-101 delivered: signed-receipt.pdf" in html
