module RefModule(input clk,rst_n,input[7:0]a,b,c,output reg[7:0]d);
reg[7:0]ar,br,cr;wire[7:0]ab=ar<br?ar:br;wire[7:0]abc=ab<cr?ab:cr;
always @(posedge clk or negedge rst_n)if(!rst_n)begin ar<=0;br<=0;cr<=0;d<=0;end
else begin ar<=a;br<=b;cr<=c;d<=abc;end
endmodule
