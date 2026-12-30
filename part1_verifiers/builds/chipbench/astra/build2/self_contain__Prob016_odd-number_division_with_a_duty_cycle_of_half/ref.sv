`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk_in,
    input wire rst,
    output reg clk_out7
);
reg [2:0] count;reg clkp,clkn;
always @(posedge clk_in or negedge rst)if(!rst)begin count<=0;clkp<=0;end
else begin count<=(count==6)?0:count+1'b1;if(count==3)clkp<=1;else if(count==6)clkp<=0;end
always @(negedge clk_in or negedge rst)if(!rst)clkn<=0;
else if(count==3)clkn<=1;else if(count==6)clkn<=0;
always @*clk_out7=clkp|clkn;
endmodule
