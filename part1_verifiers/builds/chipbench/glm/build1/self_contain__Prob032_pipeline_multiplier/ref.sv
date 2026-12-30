module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic [3:0] mul_a,
    input  logic [3:0] mul_b,
    output logic [7:0] mul_out
);
    logic [7:0] stage1;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin stage1 <= 0; mul_out <= 0; end
        else begin stage1 <= mul_a * mul_b; mul_out <= stage1; end
    end
endmodule
