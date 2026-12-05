package com.example.payment.exception;

public class PaymentNotFoundException extends RuntimeException {

	public PaymentNotFoundException(Long id) {
		super("Payment " + id + " not found");
	}
}
