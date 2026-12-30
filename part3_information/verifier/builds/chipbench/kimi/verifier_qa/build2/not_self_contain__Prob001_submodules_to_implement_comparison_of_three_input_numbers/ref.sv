module RefModule(input clk,rst_n,input[7:0]a,b,c,output reg[7:0]d);reg[7:0]first;
wire[7:0]ab=(a<b)?a:b;wire[7:0]minimum=(ab<c)?ab:c;
always @(posedge clk or negedge rst_n)if(!rst_n)begin first<=0;d<=0;end else begin first<=minimum;d<=first;end endmodule
