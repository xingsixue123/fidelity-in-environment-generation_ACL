module RefModule(input clk,rst_n,pass_request,output reg[7:0]clock,output reg red,yellow,green);
localparam RED=0,GREEN=1,YELLOW=2;reg[1:0]state;reg[7:0]count;reg[1:0]startup;reg red_enable,yellow_enable,green_enable;
always @*clock=count;
always @(posedge clk or negedge rst_n)if(!rst_n)begin state<=RED;count<=10;startup<=0;red_enable<=0;yellow_enable<=0;green_enable<=0;red<=0;yellow<=0;green<=0;end else begin
 red<=red_enable;yellow<=yellow_enable;green<=green_enable;
 if(startup!=3)begin red_enable<=0;yellow_enable<=0;green_enable<=0;startup<=startup+1;case(startup)0:count<=9;1:begin count<=8;red_enable<=1;end 2:begin count<=10;state<=RED;red_enable<=1;end endcase end
 else begin red_enable<=state==RED;yellow_enable<=state==YELLOW;green_enable<=state==GREEN;
  if(state==GREEN&&pass_request&&count>10)count<=10;
  else if(count==1)case(state)RED:count<=10;GREEN:count<=60;YELLOW:count<=5;endcase
  else count<=count-1;
  if(count==3)case(state)RED:state<=GREEN;GREEN:state<=YELLOW;YELLOW:state<=RED;endcase
 end end endmodule
