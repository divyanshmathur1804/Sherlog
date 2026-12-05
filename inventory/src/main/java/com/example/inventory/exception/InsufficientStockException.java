package com.example.inventory.exception;

public class InsufficientStockException extends RuntimeException {

	public InsufficientStockException(String productId, int requested, int available) {
		super("Cannot reserve " + requested + " of product " + productId + ": only " + available + " available");
	}
}
