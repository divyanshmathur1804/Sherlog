package com.example.inventory.fault;

public class FaultInjectedException extends RuntimeException {

	public FaultInjectedException(String fault) {
		// Callers see this message, so it must not say that the failure is injected.
		super("Stock reservation failed");
	}
}
