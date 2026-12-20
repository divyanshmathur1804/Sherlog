package com.example.payments.exception;

public class PaymentNotFoundException extends RuntimeException {

	public PaymentNotFoundException(Long id) {
		super("Payment " + id + " not found");
	}
}
