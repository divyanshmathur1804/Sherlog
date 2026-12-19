package com.example.inventory.controller;

import java.net.URI;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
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
import com.example.inventory.fault.FaultInjectedException;
import com.example.inventory.fault.FaultState;
import com.example.inventory.service.InventoryService;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/inventory")
public class InventoryController {

	private static final Logger log = LoggerFactory.getLogger(InventoryController.class);

	private final InventoryService inventoryService;

	private final FaultState faultState;

	public InventoryController(InventoryService inventoryService, FaultState faultState) {
		this.inventoryService = inventoryService;
		this.faultState = faultState;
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
		// Fault injection: fail before touching the DB. Search logs for fault=reserve-failure.
		if (faultState.isEnabled(FaultState.RESERVE_FAILURE)) {
			log.atError()
					.addKeyValue("fault", FaultState.RESERVE_FAILURE)
					.addKeyValue("productId", productId)
					.addKeyValue("requested", request.quantity())
					.log("INJECTED FAULT reserve-failure: failing stock reservation with HTTP 500");
			throw new FaultInjectedException(FaultState.RESERVE_FAILURE);
		}
		return inventoryService.reserve(productId, request.quantity());
	}
}
