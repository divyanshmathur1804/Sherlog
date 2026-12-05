package com.example.inventory.controller;

import java.net.URI;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.inventory.dto.CreateInventoryItemRequest;
import com.example.inventory.dto.InventoryItemResponse;
import com.example.inventory.dto.ReserveStockRequest;
import com.example.inventory.service.InventoryService;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/inventory")
public class InventoryController {

	private final InventoryService inventoryService;

	public InventoryController(InventoryService inventoryService) {
		this.inventoryService = inventoryService;
	}

	@PostMapping
	public ResponseEntity<InventoryItemResponse> createItem(@Valid @RequestBody CreateInventoryItemRequest request) {
		InventoryItemResponse created = inventoryService.createItem(request);
		return ResponseEntity.created(URI.create("/api/inventory/" + created.productId())).body(created);
	}

	@GetMapping("/{productId}")
	public InventoryItemResponse getItem(@PathVariable String productId) {
		return inventoryService.getItem(productId);
	}

	@PostMapping("/{productId}/reserve")
	public InventoryItemResponse reserve(@PathVariable String productId,
			@Valid @RequestBody ReserveStockRequest request) {
		return inventoryService.reserve(productId, request.quantity());
	}
}
