`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire clk,
 input wire rst_n,
 input wire pass_request,
 output logic [8-1:0] clock,
 output logic red,
 output logic yellow,
 output logic green
);

integer phase,startup;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin phase<=0; startup<=0; clock<=10; red<=0; yellow<=0; green<=0; end
 else if(startup<3) begin
  startup<=startup+1;
  if(startup==2) begin red<=1; clock<=10; end
  else clock<=clock-1'b1;
 end else if(clock==1) begin
  case(phase)
  0:begin phase<=1; clock<=60; red<=0; green<=1; end
  1:begin phase<=2; clock<=5; green<=0; yellow<=1; end
  2:begin phase<=0; clock<=10; yellow<=0; red<=1; end
  endcase
 end else if(phase==1 && pass_request && clock>10) clock<=10;
 else clock<=clock-1'b1;

endmodule
