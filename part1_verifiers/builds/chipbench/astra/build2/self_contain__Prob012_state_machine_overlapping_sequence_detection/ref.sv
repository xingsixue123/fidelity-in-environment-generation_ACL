`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst,
    input wire data,
    output reg flag
);
reg [3:0] history;reg accept;
always @(posedge clk or negedge rst)if(!rst)begin history<=0;accept<=0;flag<=0;end
else begin history<={history[2:0],data};accept<=({history[2:0],data}==4'b1011);flag<=accept;end
endmodule
