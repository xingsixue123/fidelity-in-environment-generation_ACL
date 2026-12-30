module RefModule(input clk, input rst_n, input [7:0] a, input [7:0] b, input [7:0] c, output [7:0] d);
reg [7:0] stage1, stage2;
wire [7:0] ab_min = (a < b) ? a : b;
wire [7:0] abc_min = (ab_min < c) ? ab_min : c;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        stage1 <= 8'd0; stage2 <= 8'd0;
    end else begin
        stage1 <= abc_min; stage2 <= stage1;
    end
end
assign d = stage2;
endmodule
