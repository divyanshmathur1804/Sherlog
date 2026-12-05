package com.example.inventory.exception;

public class InventoryItemNotFoundException extends RuntimeException {

	public InventoryItemNotFoundException(String productId) {
		super("No inventory for product " + productId);
	}
}
