`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [3:0] gray_out
);
reg [3:0] count; reg phase;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin count<=0;phase<=0;gray_out<=0;end
 else begin phase<=~phase; if(phase) begin count<=count+4'd1;gray_out<=((count+4'd1)>>1)^(count+4'd1);end end
endmodule
