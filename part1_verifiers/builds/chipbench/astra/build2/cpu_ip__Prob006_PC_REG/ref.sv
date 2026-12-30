`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst,
    input wire [5:0] stall,
    input wire flush,
    input wire [31:0] new_pc,
    input wire branch_flag_i,
    input wire [31:0] branch_target_address_i,
    output reg [31:0] pc,
    output reg ce
);
always @(posedge clk) begin
ce<=!rst;
if(!ce) pc<=0;
else if(flush) pc<=new_pc;
else if(!stall[0]) begin if(branch_flag_i) pc<=branch_target_address_i; else pc<=pc+32'd4; end
end
endmodule
