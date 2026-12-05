package com.example.inventory.exception;

public class InventoryItemAlreadyExistsException extends RuntimeException {

	public InventoryItemAlreadyExistsException(String productId) {
		super("Inventory for product " + productId + " already exists");
	}
}
