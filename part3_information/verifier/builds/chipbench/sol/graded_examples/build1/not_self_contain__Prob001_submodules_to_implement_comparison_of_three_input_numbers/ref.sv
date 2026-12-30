module RefModule(input clk,rst_n,input [7:0] a,b,c,output reg [7:0] d);
reg [7:0] first;
always @(posedge clk or negedge rst_n) if(!rst_n) begin first<=0; d<=0; end else begin first <= (a<b ? (a<c?a:c) : (b<c?b:c)); d<=first; end
endmodule
