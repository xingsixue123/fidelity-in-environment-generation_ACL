`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green);
integer state,flags,displayed;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin state<=0; flags<=0; displayed<=0; clock<=10; red<=0; yellow<=0; green<=0; end
 else begin
  if(state==0) state<=1;
  else if(clock==3) case(state) 1:state<=2; 2:state<=3; 3:state<=1; endcase
  flags<=state; displayed<=flags;
  red<=(flags==1); green<=(flags==2); yellow<=(flags==3);
  if(flags!=displayed) case(flags) 1:clock<=10; 2:clock<=60; 3:clock<=5; endcase
  else if(displayed==2 && pass_request && clock>10) clock<=10;
  else clock<=clock-1'b1;
 end
endmodule
