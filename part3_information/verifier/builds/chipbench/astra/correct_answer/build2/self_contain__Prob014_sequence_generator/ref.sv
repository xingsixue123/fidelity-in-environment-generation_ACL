`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    output logic data
);

integer phase;
always @(posedge clk or negedge rst_n)
 if(!rst_n)begin phase<=0;data<=0;end
 else begin data<=(phase==2 || phase==4 || phase==5);phase<=(phase==5)?0:phase+1;end
endmodule
