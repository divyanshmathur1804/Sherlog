package com.example.orders.service;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import com.example.orders.dto.InventoryItemResponse;
import com.example.orders.dto.ReserveStockRequest;
import com.example.orders.exception.DependencyFailureException;

@Component
public class InventoryClient {

	static final String DEPENDENCY = "inventory";

	private final RestClient restClient;

	public InventoryClient(RestClient.Builder builder,
			@Value("${inventory.base-url:http://localhost:8082}") String baseUrl) {
		this.restClient = builder.baseUrl(baseUrl).build();
	}

	public InventoryItemResponse reserveStock(String productId, Integer quantity) {
		try {
			return restClient.post()
					.uri("/api/inventory/{productId}/reserve", productId)
					.contentType(MediaType.APPLICATION_JSON)
					.body(new ReserveStockRequest(quantity))
					.retrieve()
					.body(InventoryItemResponse.class);
		}
		catch (RestClientResponseException ex) {
			// Inventory answered, but with an error status.
			throw new DependencyFailureException(DEPENDENCY, productId, quantity,
					ex.getStatusCode().value(), "Inventory service responded with " + ex.getStatusCode().value(), ex);
		}
		catch (ResourceAccessException ex) {
			// No response at all: connection refused, DNS failure, timeout.
			throw new DependencyFailureException(DEPENDENCY, productId, quantity,
					null, "Inventory service is unreachable", ex);
		}
	}
}
