module RefModule (input clk, input rst_n, input [3:0] mul_a, input [3:0] mul_b, output reg [7:0] mul_out);

reg [7:0] partial;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin partial<=0;mul_out<=0;end
 else begin partial<=mul_a*mul_b;mul_out<=partial;end
end
endmodule
