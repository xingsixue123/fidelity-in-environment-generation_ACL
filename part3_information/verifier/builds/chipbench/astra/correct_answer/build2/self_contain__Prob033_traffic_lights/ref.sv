`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green
);

integer startup,phase;
always @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin startup<=0;phase<=0;clock<=10;red<=0;green<=0;yellow<=0;end
 else if(startup<2)begin startup<=startup+1;clock<=clock-1'b1;end
 else if(startup==2)begin startup<=3;phase<=0;clock<=10;red<=1;end
 else if(clock==1)begin
  case(phase)
   0:begin phase<=1;clock<=60;red<=0;green<=1;end
   1:begin phase<=2;clock<=5;green<=0;yellow<=1;end
   2:begin phase<=0;clock<=10;yellow<=0;red<=1;end
  endcase
 end else if(phase==1 && pass_request && clock>10)clock<=10;
 else clock<=clock-1'b1;
end
endmodule
