package com.example.inventory.fault;

import java.util.Set;

public class UnknownFaultException extends RuntimeException {

	public UnknownFaultException(String fault, Set<String> known) {
		super("Unknown fault '" + fault + "'. Known faults: " + known);
	}
}
