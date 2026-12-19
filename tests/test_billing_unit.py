from decimal import Decimal
from types import SimpleNamespace
import pytest
from models.invoice import Invoice, InvoiceError
from models import invoice as invoice_module


def test_validate_items_normalizes_values():
    assert Invoice.validate_items([{'description':' Visit ','quantity':'2','unit_price':'12.5'}]) == [
        {'description':'Visit','quantity':2,'unit_price':Decimal('12.50')}]


@pytest.mark.parametrize('items', [[], [{'description':'','quantity':'1','unit_price':'2'}],
    [{'description':'x','quantity':'0','unit_price':'2'}],
    [{'description':'x','quantity':'1','unit_price':'-1'}],
    [{'description':'x','quantity':'bad','unit_price':'2'}]])
def test_invalid_items_are_rejected(items):
    with pytest.raises(InvoiceError):
        Invoice.validate_items(items)


def test_create_rejects_unknown_appointment(monkeypatch):
    monkeypatch.setattr(invoice_module.InvoiceRepository,'appointment_summary',lambda _id: None)
    with pytest.raises(LookupError):
        Invoice.create(99, 4, [{'description':'Visit','quantity':1,'unit_price':'10'}])


def test_create_rejects_cancelled_appointment(monkeypatch):
    monkeypatch.setattr(invoice_module.InvoiceRepository,'appointment_summary',lambda _id: SimpleNamespace(status='Cancelled',patient_id=2))
    with pytest.raises(InvoiceError):
        Invoice.create(99, 4, [{'description':'Visit','quantity':1,'unit_price':'10'}])


def test_create_delegates_persistence_to_repository(monkeypatch):
    monkeypatch.setattr(invoice_module.InvoiceRepository,'appointment_summary',lambda _id: SimpleNamespace(status='Completed',patient_id=2))
    monkeypatch.setattr(invoice_module.InvoiceRepository,'invoice_exists_for_appointment',lambda _id: False)
    seen = {}
    def save(aid,pid,creator,items):
        seen.update(aid=aid,pid=pid,creator=creator,items=items)
        return 21
    monkeypatch.setattr(invoice_module.InvoiceRepository,'create',save)
    assert Invoice.create(99,4,[{'description':'Visit','quantity':'2','unit_price':'10'}]) == 21
    assert seen['pid'] == 2 and seen['items'][0]['unit_price'] == Decimal('10.00')


def test_invalid_payment_status_is_rejected():
    with pytest.raises(InvoiceError):
        Invoice.update_status(21,'Refunded')
