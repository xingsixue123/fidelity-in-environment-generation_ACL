`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst,
    input wire data,
    output reg flag
);
reg [2:0] state;
always @(posedge clk or negedge rst) if(!rst)state<=0;
else if(state==4)state<=data?1:0;else if(data)state<=state+1'b1;
always @* flag=rst && state==4;
endmodule
