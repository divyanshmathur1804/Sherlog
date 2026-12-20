package com.example.inventory.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.inventory.dto.CreateInventoryItemRequest;
import com.example.inventory.dto.InventoryItemResponse;
import com.example.inventory.exception.InsufficientStockException;
import com.example.inventory.exception.InventoryItemAlreadyExistsException;
import com.example.inventory.exception.InventoryItemNotFoundException;
import com.example.inventory.fault.SlowDbFault;
import com.example.inventory.model.InventoryItem;
import com.example.inventory.repository.InventoryRepository;

@Service
public class InventoryService {

	private static final Logger log = LoggerFactory.getLogger(InventoryService.class);

	private final InventoryRepository inventoryRepository;

	private final SlowDbFault slowDbFault;

	public InventoryService(InventoryRepository inventoryRepository, SlowDbFault slowDbFault) {
		this.inventoryRepository = inventoryRepository;
		this.slowDbFault = slowDbFault;
	}

	@Transactional
	public InventoryItemResponse createItem(CreateInventoryItemRequest request) {
		if (inventoryRepository.existsByProductId(request.productId())) {
			throw new InventoryItemAlreadyExistsException(request.productId());
		}
		InventoryItem saved = inventoryRepository.save(
				new InventoryItem(request.productId(), request.availableQuantity()));

		log.atInfo()
				.addKeyValue("productId", saved.getProductId())
				.addKeyValue("availableQuantity", saved.getAvailableQuantity())
				.log("Inventory item created");

		return InventoryItemResponse.from(saved);
	}

	@Transactional(readOnly = true)
	public InventoryItemResponse getItem(String productId) {
		return InventoryItemResponse.from(findItem(productId));
	}

	@Transactional
	public InventoryItemResponse reserve(String productId, int quantity) {
		// Fault injection: slow database. Search logs for fault=slow-db.
		slowDbFault.applyIfEnabled(productId);
		InventoryItem item = findItem(productId);
		if (!item.hasStock(quantity)) {
			log.atWarn()
					.addKeyValue("productId", productId)
					.addKeyValue("requested", quantity)
					.addKeyValue("available", item.getAvailableQuantity())
					.log("Stock reservation rejected");
			throw new InsufficientStockException(productId, quantity, item.getAvailableQuantity());
		}
		item.reserve(quantity);
		// Flush now so a concurrent-update conflict surfaces inside this method.
		InventoryItem saved = inventoryRepository.saveAndFlush(item);

		log.atInfo()
				.addKeyValue("productId", productId)
				.addKeyValue("reserved", quantity)
				.addKeyValue("availableQuantity", saved.getAvailableQuantity())
				.log("Stock reserved");

		return InventoryItemResponse.from(saved);
	}

	private InventoryItem findItem(String productId) {
		return inventoryRepository.findByProductId(productId)
				.orElseThrow(() -> new InventoryItemNotFoundException(productId));
	}
}
