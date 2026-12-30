module RefModule(input clk, input rst_n, input [7:0] a, input [7:0] b, input [7:0] c, output logic [7:0] d);
reg [7:0] min1;always @(posedge clk or negedge rst_n) if(!rst_n) begin min1<=0;d<=0;end else begin min1<=(a<b?a:b)<c?(a<b?a:b):c;d<=min1;end
endmodule
