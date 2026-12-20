package com.example.orders.dto;

import java.math.BigDecimal;
import java.time.Instant;

import com.example.orders.model.Order;
import com.example.orders.model.OrderStatus;

public record OrderResponse(
		Long id,
		String customerId,
		String productId,
		Integer quantity,
		BigDecimal unitPrice,
		BigDecimal totalAmount,
		OrderStatus status,
		Instant createdAt) {

	public static OrderResponse from(Order order) {
		return new OrderResponse(
				order.getId(),
				order.getCustomerId(),
				order.getProductId(),
				order.getQuantity(),
				order.getUnitPrice(),
				order.getTotalAmount(),
				order.getStatus(),
				order.getCreatedAt());
	}
}
