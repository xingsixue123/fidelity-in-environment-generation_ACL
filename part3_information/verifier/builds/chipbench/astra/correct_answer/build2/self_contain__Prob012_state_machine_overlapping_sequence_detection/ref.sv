`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag
);

reg [3:0] history;
always @(posedge clk or negedge rst)
 if(!rst)begin history<=0;flag<=0;end
 else begin history<={history[2:0],data};flag<=(history==4'b1011);end
endmodule
