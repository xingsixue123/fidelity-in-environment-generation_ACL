// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire pass_request,
  output logic [7:0] clock,
  output logic red,
  output logic yellow,
  output logic green
);
integer state;
always @(posedge clk or negedge rst_n) if(!rst_n) begin state<=0;clock<=10;red<=0;yellow<=0;green<=0;end
else case(state)
0,1:begin clock<=clock-1'b1;state<=state+1;end
2:begin clock<=10;red<=1;state<=3;end
3:if(clock==1) begin clock<=60;red<=0;green<=1;state<=4;end else clock<=clock-1'b1;
4:if(clock==1) begin clock<=5;green<=0;yellow<=1;state<=5;end else if(pass_request && clock>10) clock<=10;else clock<=clock-1'b1;
5:if(clock==1) begin clock<=10;yellow<=0;red<=1;state<=3;end else clock<=clock-1'b1;
endcase
endmodule
