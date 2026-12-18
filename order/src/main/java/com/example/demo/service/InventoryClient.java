package com.example.demo.service;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import com.example.demo.dto.InventoryItemResponse;
import com.example.demo.dto.ReserveStockRequest;

@Component
public class InventoryClient {

	private final RestClient restClient;

	public InventoryClient(RestClient.Builder builder,
			@Value("${inventory.base-url:http://localhost:8082}") String baseUrl) {
		this.restClient = builder.baseUrl(baseUrl).build();
	}

	public InventoryItemResponse reserveStock(String productId, Integer quantity) {
		return restClient.post()
				.uri("/api/inventory/{productId}/reserve", productId)
				.contentType(MediaType.APPLICATION_JSON)
				.body(new ReserveStockRequest(quantity))
				.retrieve()
				.body(InventoryItemResponse.class);
	}
}
