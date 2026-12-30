// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green);
integer boot;integer color;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin boot<=0;color<=0;clock<=10;red<=0;yellow<=0;green<=0; end
  else begin if(boot<3)begin
 boot<=boot+1;if(boot==2)begin clock<=10;red<=1;end else clock<=clock-1'b1;
end else if(clock==1)begin
 case(color)
 0:begin color<=1;clock<=60;red<=0;green<=1;end
 1:begin color<=2;clock<=5;green<=0;yellow<=1;end
 2:begin color<=0;clock<=10;yellow<=0;red<=1;end
 endcase
end else if(color==1 && pass_request && clock>10)clock<=10;
else clock<=clock-1'b1; end
end
endmodule
