`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst,
    input wire [5:0] stall,
    input wire flush,
    input wire [31:0] new_pc,
    input wire branch_flag_i,
    input wire [31:0] branch_target_address_i,
    output logic [31:0] pc,
    output logic ce
);
always @(posedge clk) begin
 ce<=!rst;
 if(!ce)pc<=0;
 else if(flush)pc<=new_pc;
 else if(!stall[0])pc<=branch_flag_i?branch_target_address_i:pc+32'd4;
end
endmodule
