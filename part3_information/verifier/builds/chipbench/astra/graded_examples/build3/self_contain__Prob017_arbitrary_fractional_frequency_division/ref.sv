`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk_in,
    input wire rst,
    output logic clk_out
);
integer phase,cycle_count;reg odd;
wire [4:0] divisor=odd?9:8;
always @(posedge clk_in or negedge rst)
 if(!rst)begin phase<=0;cycle_count<=0;odd<=0;clk_out<=0;end
 else begin
  clk_out<=(phase<=((divisor>>2)+1));
  phase<=(phase==divisor-1)?0:phase+1;
  cycle_count<=(cycle_count==86)?0:cycle_count+1;
  if(cycle_count==23||cycle_count==86)odd<=~odd;
 end
endmodule
