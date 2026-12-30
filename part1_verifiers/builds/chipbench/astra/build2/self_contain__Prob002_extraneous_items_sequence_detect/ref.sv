`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire a,
    output reg match
);
reg [8:0] history;reg front,back;
always @(posedge clk or negedge rst_n) if(!rst_n)begin history<=0;front<=0;back<=0;end
else begin history<={history[7:0],a};front<=(history[8:6]==3'b011);back<=(history[2:0]==3'b110);end
always @* match=front & back;
endmodule
