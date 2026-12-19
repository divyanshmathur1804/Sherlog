package com.example.inventory.fault;

public class FaultInjectedException extends RuntimeException {

	public FaultInjectedException(String fault) {
		super("Injected fault '" + fault + "' is active");
	}
}
