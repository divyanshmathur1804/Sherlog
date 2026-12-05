package com.example.inventory.model;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	private Long id;

	@Column(nullable = false, unique = true)
	private String productId;

	@Column(nullable = false)
	private Integer availableQuantity;

	// Optimistic locking: stops two concurrent reservations from both
	// succeeding against the same stock.
	@Version
	private Long version;

	@Column(nullable = false)
	private Instant updatedAt;

	protected InventoryItem() {
		// required by JPA
	}

	public InventoryItem(String productId, Integer availableQuantity) {
		this.productId = productId;
		this.availableQuantity = availableQuantity;
	}

	@PrePersist
	@PreUpdate
	void touch() {
		this.updatedAt = Instant.now();
	}

	public boolean hasStock(int quantity) {
		return availableQuantity >= quantity;
	}

	public void reserve(int quantity) {
		if (!hasStock(quantity)) {
			throw new IllegalStateException("Not enough stock for " + productId);
		}
		this.availableQuantity -= quantity;
	}

	public Long getId() {
		return id;
	}

	public String getProductId() {
		return productId;
	}

	public Integer getAvailableQuantity() {
		return availableQuantity;
	}

	public Instant getUpdatedAt() {
		return updatedAt;
	}
}
