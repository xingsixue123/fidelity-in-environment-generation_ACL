// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output logic [8-1:0] clock,
    output logic red,
    output logic yellow,
    output logic green
);
integer startup;
integer state;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin startup<=0; state<=0; clock<=10; red<=0; yellow<=0; green<=0; end
 else if(startup<3) begin
  startup<=startup+1;
  if(startup==2) begin state<=0; clock<=10; red<=1; end
  else clock<=clock-1'b1;
 end else begin
  if(clock==1) begin
   case(state)
    0:begin state<=1; red<=0; green<=1; yellow<=0; clock<=60; end
    1:begin state<=2; red<=0; green<=0; yellow<=1; clock<=5; end
    2:begin state<=0; red<=1; green<=0; yellow<=0; clock<=10; end
   endcase
  end else if(state==1 && pass_request && clock>10) clock<=10;
  else clock<=clock-1'b1;
 end
end
endmodule
