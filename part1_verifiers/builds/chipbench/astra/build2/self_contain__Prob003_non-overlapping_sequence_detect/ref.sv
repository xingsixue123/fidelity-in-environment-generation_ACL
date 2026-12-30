`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire data,
    output reg match,
    output reg not_match
);
reg [4:0] history;integer position;reg complete,good;
always @(posedge clk or negedge rst_n)if(!rst_n)begin history<=0;position<=0;complete<=0;good<=0;end
else begin history<={history[3:0],data};complete<=(position==5);
if(position==5)begin good<=({history,data}==6'b011100);position<=0;end else position<=position+1;end
always @* begin match=rst_n && complete && good;not_match=rst_n && complete && !good;end
endmodule
