module RefModule(input clk, input rst_n, input [3:0] mul_a, input [3:0] mul_b, output logic [7:0] mul_out);
reg [7:0] product1;always @(posedge clk or negedge rst_n) if(!rst_n) begin product1<=0;mul_out<=0;end else begin product1<=mul_a*mul_b;mul_out<=product1;end
endmodule
