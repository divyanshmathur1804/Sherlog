package com.example.payments.dto;

import java.math.BigDecimal;
import java.time.Instant;

import com.example.payments.model.Payment;
import com.example.payments.model.PaymentMethod;
import com.example.payments.model.PaymentStatus;

public record PaymentResponse(
		Long id,
		Long orderId,
		BigDecimal amount,
		PaymentMethod method,
		PaymentStatus status,
		Instant createdAt) {

	public static PaymentResponse from(Payment payment) {
		return new PaymentResponse(
				payment.getId(),
				payment.getOrderId(),
				payment.getAmount(),
				payment.getMethod(),
				payment.getStatus(),
				payment.getCreatedAt());
	}
}
