package com.eexpinor.assistant;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import javax.sql.DataSource;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.PromptChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentMetadata;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore.PgIdType;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.lang.NonNull;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Controller;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

import com.pgvector.PGvector;

@SpringBootApplication
public class AssistantApplication {

	public static void main(String[] args) {
		SpringApplication.run(AssistantApplication.class, args);
	}

	@Bean
	PromptChatMemoryAdvisor promptChatMemoryAdvisor(DataSource dataSource) {
		var jdbc = JdbcChatMemoryRepository
				.builder()
				.dataSource(dataSource)
				.build();

		var mwa = MessageWindowChatMemory
				.builder()
				.chatMemoryRepository(jdbc)
				.build();

		var pcma = PromptChatMemoryAdvisor
				.builder(mwa)
				.build();

		return pcma;
	}

	 @Bean
    public JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }
	
    @Bean
    FinancialProductVectorStore pgVectorStore(JdbcTemplate jdbcTemplate, EmbeddingModel embeddingModel) {
		return new FinancialProductVectorStore(
				PgVectorStore.builder(jdbcTemplate, embeddingModel)
						.idType(PgIdType.INTEGER)
						.vectorTableName("financial_products")
						.vectorTableValidationsEnabled(false)
						.initializeSchema(false)
						.distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE),
				jdbcTemplate,
				"financial_products"
		);
    }
}


interface ProductRepository extends ListCrudRepository<FinancialProduct, Integer> {

}

@Table("financial_products")
record FinancialProduct(
		@Id int id,

		@Column("product_name") String productName,

		@Column("product_type") String productType,

		String bank,

		@Column("long_description") String longDescription,

		@Column("embedding") double[] embedding) {
}

class FinancialProductVectorStore extends PgVectorStore {

	private final JdbcTemplate jdbcTemplate;
	private final String vectorTableName;
	private final FinancialProductRowMapper documentRowMapper;
	protected FinancialProductVectorStore(PgVectorStoreBuilder builder, JdbcTemplate jdbcTemplate, String vectorTableName) {
		super(builder);
		this.jdbcTemplate = jdbcTemplate;
		this.vectorTableName = vectorTableName;
		this.documentRowMapper = new FinancialProductRowMapper();
	}

	@Override
	@NonNull
	public List<Document> doSimilaritySearch(@NonNull SearchRequest request) {

		String nativeFilterExpression = (request.getFilterExpression() != null)
				? this.filterExpressionConverter.convertExpression(request.getFilterExpression())
				: "";

		String jsonPathFilter = "";

		if (StringUtils.hasText(nativeFilterExpression)) {
			jsonPathFilter = " AND metadata::jsonb @@ '" + nativeFilterExpression + "'::jsonpath ";
		}

		double distance = 1 - request.getSimilarityThreshold();

		PGvector queryEmbedding = getQueryEmbedding(request.getQuery());

		return jdbcTemplate.query(
				String.format(this.getDistanceType().similaritySearchSqlTemplate, vectorTableName,
						jsonPathFilter),
				this.documentRowMapper, queryEmbedding, queryEmbedding, distance, request.getTopK());

	}

	private static class FinancialProductRowMapper implements RowMapper<Document> {
     

    @Override
	public Document mapRow(@NonNull ResultSet rs, int rowNum) throws SQLException {
		int id = rs.getInt("id");
		String productName = rs.getString("product_name");
		String productType = rs.getString("product_type");
		String bank = rs.getString("bank");
		String description = rs.getString("long_description");
		Float distance = rs.getFloat("distance");

		Map<String, Object> metadata = new HashMap<>();
		metadata.put("product_name", productName);
		metadata.put("product_type", productType);
		metadata.put("bank", bank);
		metadata.put(DocumentMetadata.DISTANCE.value(), distance);

		return Document.builder()
				.id(String.valueOf(id))
				.text("id: %s, name: %s, description: %s".formatted(id, productName, description))
				.metadata(metadata)
				.score(1.0 - distance)
				.build();
	}

}
	
	private PGvector getQueryEmbedding(String query) {
		float[] embedding = this.embeddingModel.embed(query);
		return new PGvector(embedding);
	}
	
}

@Controller
@ResponseBody
class AssistantController {
 
	private final ChatClient ai;


	public AssistantController(PromptChatMemoryAdvisor promptChatMemoryAdvisor, ChatClient.Builder ai,
		ProductRepository repository, FinancialProductVectorStore vectorStore, ProductScheduler ProductScheduler) {
	 
		var system = """
			You are an AI assistant in Ecuador Demo Bank in Spanish, that helps customers obtain banking products\s
			from Demo branches in Quito, Pichincha and Guayaquil.\s
			Product information will be provided below. \s
			If no product details are available, reply politely: \s
			“Lo sentimos, actualmente no tenemos información sobre productos disponibles. \s
			Llame al +593 XX XXX XXXX o escriba a support@demo.com para solicitar ayuda.”.
			""" ;
		this.ai = ai	
				.defaultSystem(system)
				.defaultAdvisors(promptChatMemoryAdvisor, new QuestionAnswerAdvisor(vectorStore))
				.defaultTools(ProductScheduler)
			
				.build();
	}

	@GetMapping("/{user}/assistant")
	String assistant(@PathVariable String user, @RequestParam String question) {
		

		return this.ai.
				prompt(question).
				advisors(a-> a.param(ChatMemory.CONVERSATION_ID, user)).
				call().
				content();
	}
}

@Component
class ProductScheduler {

    @Tool(description = "programar una cita para recoger un producto en Quito, Pichincha o Guayaquil.")
    String scheduleProduct(
        @ToolParam(description = "the id of the product") int ProductId,
        @ToolParam(description = "the name of the product") String productName
    ) {
        System.out.println("scheduleProduct: " + ProductId + " " + productName + ".");
        return Instant
            .now()
            .plus(3, ChronoUnit.DAYS)
            .toString();
    }
}