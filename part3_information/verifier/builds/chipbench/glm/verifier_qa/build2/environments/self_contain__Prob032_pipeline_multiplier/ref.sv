module RefModule(input clk, input rst_n, input [3:0] mul_a, input [3:0] mul_b, output reg [7:0] mul_out);
reg [3:0] stage_a, stage_b;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        stage_a <= 4'd0; stage_b <= 4'd0; mul_out <= 8'd0;
    end else begin
        stage_a <= mul_a; stage_b <= mul_b;
        mul_out <= stage_a * stage_b;
    end
end
endmodule
