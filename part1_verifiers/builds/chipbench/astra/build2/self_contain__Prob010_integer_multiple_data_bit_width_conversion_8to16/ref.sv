`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output reg valid_out,
    output reg [15:0] data_out
);
reg [7:0] first;reg pending;
always @(posedge clk or negedge rst_n)if(!rst_n)begin first<=0;pending<=0;valid_out<=0;data_out<=0;end
else begin valid_out<=0;if(valid_in)begin
pending<=!pending;if(!pending)first<=data_in;else begin data_out<={first,data_in};valid_out<=1;end end end
endmodule
