"""Order read use cases enforcing strict owner/admin authorization."""

from __future__ import annotations

from uuid import UUID

from src.application.dtos.orders import OrderDTO
from src.domain.entities.order import Order
from src.domain.exceptions import EntityNotFoundError, PermissionDeniedError
from src.domain.interfaces.repositories import OrderRepository
from src.domain.value_objects.role import UserRole


def to_order_dto(order: Order) -> OrderDTO:
    """Convert an Order domain entity into its immutable boundary DTO."""
    return OrderDTO(
        id=order.id,
        reservation_id=order.reservation_id,
        event_id=order.event_id,
        seat_id=order.seat_id,
        user_id=order.user_id,
        amount_cents=order.amount.amount_cents,
        currency=order.amount.currency,
        provider=order.provider.value,
        status=order.status.value,
        transaction_id=order.transaction_id,
        ticket_code=str(order.ticket_code) if order.ticket_code is not None else None,
        idempotency_key=order.idempotency_key,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


class ListUserOrdersUseCase:
    """Lists all orders belonging to the authenticated user."""

    def __init__(self, *, order_repository: OrderRepository) -> None:
        self._order_repository = order_repository

    def execute(self, *, user_id: int) -> list[OrderDTO]:
        return [to_order_dto(order) for order in self._order_repository.list_by_user(user_id)]


class GetOrderDetailUseCase:
    """Returns a single order if owned by requester or requester is ADMIN."""

    def __init__(self, *, order_repository: OrderRepository) -> None:
        self._order_repository = order_repository

    def execute(self, *, order_id: UUID, actor_user_id: int, actor_role: UserRole) -> OrderDTO:
        order = self._order_repository.get_by_id(order_id)
        if order is None:
            raise EntityNotFoundError(f"Order '{order_id}' not found.")
        if order.user_id != actor_user_id and actor_role != UserRole.ADMIN:
            raise PermissionDeniedError("Not authorized to view this order.")
        return to_order_dto(order)
