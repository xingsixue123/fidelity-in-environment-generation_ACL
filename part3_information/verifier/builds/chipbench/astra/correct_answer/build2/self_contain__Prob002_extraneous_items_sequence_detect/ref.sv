`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match
);

reg [8:0] history;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin history<=0;match<=0;end
 else begin history<={history[7:0],a};match<=((history & 9'b111000111)==9'b011000110);end
endmodule
