module RefModule(input clk,rst_n,input[7:0]a,b,c,output reg[7:0]d);
reg[7:0]m;wire[7:0]ab=a<b?a:b;always @(posedge clk or negedge rst_n)if(!rst_n)begin m<=0;d<=0;end else begin m<=ab<c?ab:c;d<=m;end
endmodule
