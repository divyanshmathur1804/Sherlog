package com.example.inventory.dto;

import java.time.Instant;

import com.example.inventory.model.InventoryItem;

public record InventoryItemResponse(
		Long id,
		String productId,
		Integer availableQuantity,
		Instant updatedAt) {

	public static InventoryItemResponse from(InventoryItem item) {
		return new InventoryItemResponse(
				item.getId(),
				item.getProductId(),
				item.getAvailableQuantity(),
				item.getUpdatedAt());
	}
}
