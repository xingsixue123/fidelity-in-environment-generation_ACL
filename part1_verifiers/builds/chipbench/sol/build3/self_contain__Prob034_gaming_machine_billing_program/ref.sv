module RefModule(clk,rst_n,money,set,boost,remain,yellow,red);
input wire clk;
input wire rst_n;
input wire [9:0] money;
input wire set;
input wire boost;
output reg [9:0] remain;
output reg yellow;
output reg red;
always @(posedge clk or negedge rst_n)if(!rst_n)begin remain<=0;yellow<=0;red<=0;end else begin yellow<=remain>0&&remain<10;red<=boost?remain<2:remain<1;if(set)remain<=remain+money;else if(remain>=(boost?2:1))remain<=remain-(boost?2:1);end
endmodule
