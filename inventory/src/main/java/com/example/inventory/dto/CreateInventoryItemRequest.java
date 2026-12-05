package com.example.inventory.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

public record CreateInventoryItemRequest(
		@NotBlank String productId,
		@NotNull @PositiveOrZero Integer availableQuantity) {
}
