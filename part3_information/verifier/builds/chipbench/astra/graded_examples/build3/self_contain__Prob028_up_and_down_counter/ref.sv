`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire mode,
    output logic [3:0] number,
    output logic zero
);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin number<=0;zero<=0;end
 else begin zero<=(number==0); if(mode) number<=(number==9)?0:number+1'b1;else number<=(number==0)?9:number-1'b1;end
endmodule
