module RefModule(input wire clk,
input wire rst_n,
input wire [3:0] mul_a,
input wire [3:0] mul_b,
output logic [7:0] mul_out);
reg [7:0] stage;always @(posedge clk or negedge rst_n) if(!rst_n) begin stage<=0;mul_out<=0;end else begin stage<=mul_a*mul_b;mul_out<=stage;end
endmodule
