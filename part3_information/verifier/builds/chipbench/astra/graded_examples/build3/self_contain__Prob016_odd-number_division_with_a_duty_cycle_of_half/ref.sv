`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk_in,
    input wire rst,
    output logic clk_out7
);
integer count;reg positive_phase,negative_phase;
always @(posedge clk_in or negedge rst)
 if(!rst) begin count<=0;positive_phase<=0;end
 else begin count<=(count==6)?0:count+1;if(count==3)positive_phase<=1;else if(count==6)positive_phase<=0;end
always @(negedge clk_in or negedge rst)
 if(!rst)negative_phase<=0;else if(count==3)negative_phase<=1;else if(count==6)negative_phase<=0;
always @* clk_out7=positive_phase|negative_phase;
endmodule
