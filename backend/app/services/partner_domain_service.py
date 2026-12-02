from app.domain.models.partner import Partner, PartnerDomain
from app.domain.partner_domains import (
    domain_suffixes,
    name_matches_domain,
    normalize_domain,
)
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import AlreadyExistsError, NotFoundError, UnprocessableError


class PartnerDomainService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def _owner(self, domain: str) -> PartnerDomain | None:
        return await self._uow.partner_domains.owner_of(domain_suffixes(domain))

    async def resolve(self, url: str) -> tuple[str, Partner | None]:
        domain = normalize_domain(url)
        if not domain:
            return domain, None
        owner = await self._owner(domain)
        if owner:
            return domain, owner.partner
        matching = [
            partner
            for partner in await self._uow.partners.list_by_name()
            if name_matches_domain(domain, partner.name, partner.slug)
        ]
        return domain, matching[0] if len(matching) == 1 else None

    async def ensure_link_allowed(self, partner: Partner, url: str) -> None:
        domain = normalize_domain(url)
        if not domain:
            raise UnprocessableError(f"Не вдалося визначити домен посилання: {url}")
        owner = await self._owner(domain)
        if owner:
            if owner.partner_id != partner.id:
                raise UnprocessableError(
                    f"Це посилання магазину {owner.partner.name}, а не {partner.name}"
                )
            return
        if not name_matches_domain(domain, partner.name, partner.slug):
            raise UnprocessableError(
                f"Домен {domain} не відповідає магазину {partner.name}. "
                "Додайте домен у налаштуваннях магазину, якщо це його сайт"
            )
        await self._uow.partner_domains.ensure(partner.id, domain)

    async def list(self, partner_id: int) -> list[PartnerDomain]:
        await self._partner(partner_id)
        return await self._uow.partner_domains.list_for_partner(partner_id)

    async def add(self, partner_id: int, value: str) -> PartnerDomain:
        await self._partner(partner_id)
        domain = normalize_domain(value)
        if not domain:
            raise UnprocessableError(f"Некоректний домен: {value}")
        taken = await self._owner(domain)
        if taken and (taken.domain == domain or taken.partner_id != partner_id):
            raise AlreadyExistsError(
                f"Домен {taken.domain} уже належить магазину {taken.partner.name}"
            )
        record = self._uow.partner_domains.add(PartnerDomain(partner_id=partner_id, domain=domain))
        await self._uow.commit()
        await self._uow.refresh(record)
        return record

    async def remove(self, partner_id: int, domain_id: int) -> None:
        record = await self._uow.partner_domains.get_by_id(domain_id)
        if not record or record.partner_id != partner_id:
            raise NotFoundError("Domain not found")
        await self._uow.partner_domains.remove(record)
        await self._uow.commit()

    async def _partner(self, partner_id: int) -> Partner:
        partner = await self._uow.partners.get_by_id(partner_id)
        if not partner:
            raise NotFoundError("Partner not found")
        return partner
