module min2(input [7:0] data_a,data_b,output [7:0] small);assign small=data_a<data_b?data_a:data_b;endmodule
module TopModule(input clk,rst_n,input [7:0] a,b,c,output reg [7:0] d);wire [7:0] m,n;reg [7:0] p;min2 u0(a,b,m),u1(m,c,n);always @(posedge clk or negedge rst_n)if(!rst_n)begin p<=0;d<=0;end else begin p<=n;d<=p;end endmodule
