`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire set,
    input wire [3:0] set_num,
    output logic zero,
    output logic [3:0] number
);
reg [3:0] count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin count<=0;number<=0;zero<=0;end
 else begin count<=set?set_num:count+4'd1; number<=count;zero<=(count==0);end
endmodule
