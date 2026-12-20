package com.example.orders.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.io.IOException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import com.example.orders.dto.InventoryItemResponse;
import com.example.orders.exception.DependencyFailureException;

class InventoryClientTests {

	private static final String URL = "http://inventory.test/api/inventory/p-1/reserve";

	private MockRestServiceServer server;

	private InventoryClient client;

	@BeforeEach
	void setUp() {
		RestClient.Builder builder = RestClient.builder();
		server = MockRestServiceServer.bindTo(builder).build();
		client = new InventoryClient(builder, "http://inventory.test");
	}

	@Test
	void returnsInventoryOnSuccess() {
		server.expect(requestTo(URL)).andRespond(withSuccess(
				"{\"id\":1,\"productId\":\"p-1\",\"availableQuantity\":7}", MediaType.APPLICATION_JSON));

		InventoryItemResponse response = client.reserveStock("p-1", 3);

		assertThat(response.availableQuantity()).isEqualTo(7);
	}

	@Test
	void upstream500IsReportedWithItsStatus() {
		server.expect(requestTo(URL)).andRespond(withServerError());

		assertThatThrownBy(() -> client.reserveStock("p-1", 3))
				.isInstanceOfSatisfying(DependencyFailureException.class, ex -> {
					assertThat(ex.getUpstreamStatus()).isEqualTo(500);
					assertThat(ex.getDependency()).isEqualTo("inventory");
					assertThat(ex.getProductId()).isEqualTo("p-1");
				});
	}

	@Test
	void upstream409IsReportedWithItsStatus() {
		server.expect(requestTo(URL)).andRespond(withStatus(HttpStatus.CONFLICT));

		assertThatThrownBy(() -> client.reserveStock("p-1", 3))
				.isInstanceOfSatisfying(DependencyFailureException.class,
						ex -> assertThat(ex.getUpstreamStatus()).isEqualTo(409));
	}

	@Test
	void noResponseHasNoUpstreamStatus() {
		server.expect(requestTo(URL)).andRespond(request -> {
			throw new IOException("Connection refused");
		});

		assertThatThrownBy(() -> client.reserveStock("p-1", 3))
				.isInstanceOfSatisfying(DependencyFailureException.class,
						ex -> assertThat(ex.getUpstreamStatus()).isNull());
	}
}
