package com.example.payments.dto;

import java.math.BigDecimal;

/** Mirrors the OrderEvent published by the order service to "orders-topic". */
public record OrderEvent(
		String orderId,
		String productId,
		Integer quantity,
		BigDecimal amount) {
}
