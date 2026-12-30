module RefModule (input clk, input rst_n, input pass_request, output reg [7:0] clock, output reg red, output reg yellow, output reg green);


reg [1:0] state,pending,enable_state;
reg [1:0] boot;

always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin clock<=10;state<=0;pending<=0;enable_state<=0;boot<=0;red<=0;yellow<=0;green<=0;end
 else begin
  if(boot<2) begin
   clock<=clock-1;
   boot<=boot+1;
  end else if(boot==2) begin
   clock<=10;state<=1;enable_state<=1;boot<=3;
   red<=1;yellow<=0;green<=0;
  end else begin
   if(clock==3) begin pending<=state==1?2:state==2?3:1;clock<=2;end
   else if(clock==2) begin enable_state<=pending;clock<=1;end
   else if(clock==1) begin
    state<=enable_state;
    red<=enable_state==1;green<=enable_state==2;yellow<=enable_state==3;
    clock<=enable_state==1?10:enable_state==2?60:5;
   end else if(state==2&&pass_request&&clock>10) clock<=10;
   else clock<=clock-1;
  end
 end
end
endmodule
