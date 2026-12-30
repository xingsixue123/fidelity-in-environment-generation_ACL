module RefModule(clk,rst_n,mul_a,mul_b,mul_out);
input wire clk;
input wire rst_n;
input wire [3:0] mul_a;
input wire [3:0] mul_b;
output reg [7:0] mul_out;
reg [7:0] p;always @(posedge clk or negedge rst_n)if(!rst_n)begin p<=0;mul_out<=0;end else begin p<=mul_a*mul_b;mul_out<=p;end
endmodule
