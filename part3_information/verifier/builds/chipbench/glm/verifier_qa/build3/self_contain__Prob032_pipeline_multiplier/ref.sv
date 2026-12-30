module RefModule(input clk, rst_n, input logic [3:0] mul_a, mul_b,
    output logic [7:0] mul_out);
    logic [7:0] stage1;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) mul_out <= 0;
        else mul_out <= stage1;
    end
    always_ff @(posedge clk) stage1 <= mul_a * mul_b;
endmodule
