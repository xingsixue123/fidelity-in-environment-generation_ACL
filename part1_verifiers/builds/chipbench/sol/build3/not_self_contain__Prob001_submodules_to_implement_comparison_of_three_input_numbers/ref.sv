module RefModule(clk,rst_n,a,b,c,d);
input wire clk;
input wire rst_n;
input wire [7:0] a;
input wire [7:0] b;
input wire [7:0] c;
output reg [7:0] d;
reg [7:0] stage;always @(posedge clk or negedge rst_n)if(!rst_n)begin stage<=0;d<=0;end else begin stage<=a<b?(a<c?a:c):(b<c?b:c);d<=stage;end
endmodule
