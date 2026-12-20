package com.example.orders.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.when;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.example.orders.dto.InventoryItemResponse;
import com.example.orders.exception.DependencyFailureException;
import com.example.orders.service.InventoryClient;
import com.example.orders.service.OrderProducer;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerTests {

	@Autowired
	private MockMvc mockMvc;

	// No inventory service or Kafka broker is available in tests / CI.
	@MockitoBean
	private InventoryClient inventoryClient;

	@MockitoBean
	private OrderProducer orderProducer;

	@Test
	void createsOrderAndReadsItBack() throws Exception {
		when(inventoryClient.reserveStock(any(), anyInt()))
				.thenReturn(new InventoryItemResponse(1L, "p-42", 10, Instant.now()));

		String body = """
				{"customerId":"c-1","productId":"p-42","quantity":3,"unitPrice":19.99}
				""";

		String location = mockMvc.perform(post("/api/orders")
						.contentType(MediaType.APPLICATION_JSON)
						.content(body))
				.andExpect(status().isCreated())
				.andExpect(header().exists("Location"))
				.andExpect(jsonPath("$.id").isNumber())
				.andExpect(jsonPath("$.totalAmount").value(59.97))
				.andExpect(jsonPath("$.status").value("CREATED"))
				.andReturn().getResponse().getHeader("Location");

		mockMvc.perform(get(location))
				.andExpect(status().isOk())
				.andExpect(jsonPath("$.customerId").value("c-1"));
	}

	@Test
	void rejectsInvalidOrder() throws Exception {
		String body = """
				{"customerId":"","productId":"p-42","quantity":0,"unitPrice":19.99}
				""";

		mockMvc.perform(post("/api/orders")
						.contentType(MediaType.APPLICATION_JSON)
						.content(body))
				.andExpect(status().isBadRequest());
	}

	@Test
	void returns404ForUnknownOrder() throws Exception {
		mockMvc.perform(get("/api/orders/999999"))
				.andExpect(status().isNotFound());
	}

	private static final String VALID_ORDER = """
			{"customerId":"c-1","productId":"p-42","quantity":3,"unitPrice":19.99}
			""";

	private void inventoryFails(Integer upstreamStatus) {
		when(inventoryClient.reserveStock(any(), anyInt())).thenThrow(new DependencyFailureException(
				"inventory", "p-42", 3, upstreamStatus, "Inventory failure", null));
	}

	@Test
	void returns502WhenInventoryAnswersWith500() throws Exception {
		inventoryFails(500);

		mockMvc.perform(post("/api/orders").contentType(MediaType.APPLICATION_JSON).content(VALID_ORDER))
				.andExpect(status().isBadGateway())
				.andExpect(jsonPath("$.dependency").value("inventory"));
	}

	@Test
	void returns503WhenInventoryIsUnreachable() throws Exception {
		inventoryFails(null);

		mockMvc.perform(post("/api/orders").contentType(MediaType.APPLICATION_JSON).content(VALID_ORDER))
				.andExpect(status().isServiceUnavailable());
	}

	@Test
	void passesThroughInventoryConflict() throws Exception {
		inventoryFails(409);

		mockMvc.perform(post("/api/orders").contentType(MediaType.APPLICATION_JSON).content(VALID_ORDER))
				.andExpect(status().isConflict());
	}
}
