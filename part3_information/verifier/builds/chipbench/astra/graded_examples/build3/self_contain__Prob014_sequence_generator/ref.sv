`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic data
);
reg [5:0] sequence_bits;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin sequence_bits<=6'b001011; data<=0; end
 else begin sequence_bits<={sequence_bits[4:0],sequence_bits[5]}; data<=sequence_bits[5]; end
endmodule
