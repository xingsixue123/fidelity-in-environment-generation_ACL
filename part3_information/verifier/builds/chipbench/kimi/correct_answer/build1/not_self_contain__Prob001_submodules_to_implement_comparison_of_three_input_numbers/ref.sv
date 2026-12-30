module RefModule(input clk,rst_n,input [7:0] a,b,c,output reg [7:0] d);
reg [7:0] ar,br,cr;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n)begin ar<=0;br<=0;cr<=0;d<=0;end
 else begin ar<=a;br<=b;cr<=c;d<=((ar<br?ar:br)<cr?(ar<br?ar:br):cr);end
end
endmodule
