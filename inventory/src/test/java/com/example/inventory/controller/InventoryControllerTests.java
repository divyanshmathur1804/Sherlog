package com.example.inventory.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InventoryControllerTests {

	@Autowired
	private MockMvc mockMvc;

	private String createItem(int quantity) throws Exception {
		// Unique product per test, since tests share one in-memory database.
		String productId = "p-" + UUID.randomUUID();
		mockMvc.perform(post("/api/inventory")
						.contentType(MediaType.APPLICATION_JSON)
						.content("{\"productId\":\"" + productId + "\",\"availableQuantity\":" + quantity + "}"))
				.andExpect(status().isCreated())
				.andExpect(header().string("Location", "/api/inventory/" + productId));
		return productId;
	}

	private String reserveBody(int quantity) {
		return "{\"quantity\":" + quantity + "}";
	}

	@Test
	void createsItemAndReadsItBack() throws Exception {
		String productId = createItem(10);

		mockMvc.perform(get("/api/inventory/" + productId))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.availableQuantity").value(10));
	}

	@Test
	void rejectsDuplicateProduct() throws Exception {
		String productId = createItem(5);

		mockMvc.perform(post("/api/inventory")
						.contentType(MediaType.APPLICATION_JSON)
						.content("{\"productId\":\"" + productId + "\",\"availableQuantity\":1}"))
				.andExpect(status().isConflict());
	}

	@Test
	void reservesStock() throws Exception {
		String productId = createItem(10);

		mockMvc.perform(post("/api/inventory/" + productId + "/reserve")
						.contentType(MediaType.APPLICATION_JSON)
						.content(reserveBody(3)))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.availableQuantity").value(7));
	}

	@Test
	void rejectsReservationBeyondAvailableStock() throws Exception {
		String productId = createItem(2);

		mockMvc.perform(post("/api/inventory/" + productId + "/reserve")
						.contentType(MediaType.APPLICATION_JSON)
						.content(reserveBody(5)))
				.andExpect(status().isConflict());

		mockMvc.perform(get("/api/inventory/" + productId))
				.andExpect(jsonPath("$.availableQuantity").value(2));
	}

	@Test
	void rejectsInvalidRequest() throws Exception {
		mockMvc.perform(post("/api/inventory")
						.contentType(MediaType.APPLICATION_JSON)
						.content("{\"productId\":\"\",\"availableQuantity\":-1}"))
				.andExpect(status().isBadRequest());
	}

	@Test
	void returns404ForUnknownProduct() throws Exception {
		mockMvc.perform(get("/api/inventory/does-not-exist"))
				.andExpect(status().isNotFound());
	}
}
