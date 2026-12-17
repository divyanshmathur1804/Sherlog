package com.example.demo.dto;

import java.time.Instant;

public record InventoryItemResponse(
		Long id,
		String productId,
		Integer availableQuantity,
		Instant updatedAt) {
}
