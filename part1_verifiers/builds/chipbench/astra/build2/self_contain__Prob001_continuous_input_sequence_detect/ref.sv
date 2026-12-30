`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire a,
    output reg match
);
reg [7:0] history;
always @(posedge clk or negedge rst_n) if(!rst_n)begin history<=0;match<=0;end
else begin history<={history[6:0],a};match<=(history==8'h71);end
endmodule
