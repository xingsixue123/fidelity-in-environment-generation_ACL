module RefModule(input clk,rst_n,pass_request,output reg [7:0] clock,output reg red,yellow,green);
 localparam IA=0,IB=1,IC=2,RED=3,GRN=4,YEL=5;reg [2:0] state;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin state<=IA;clock<=10;red<=0;yellow<=0;green<=0;end
  else case(state)
   IA:begin clock<=clock-1;state<=IB;end IB:begin clock<=clock-1;state<=IC;end
   IC:begin clock<=10;red<=1;state<=RED;end
   RED:if(clock==1)begin clock<=60;red<=0;green<=1;state<=GRN;end else clock<=clock-1;
   GRN:if(clock==1)begin clock<=5;green<=0;yellow<=1;state<=YEL;end else if(pass_request&&clock>10)clock<=10;else clock<=clock-1;
   YEL:if(clock==1)begin clock<=10;yellow<=0;red<=1;state<=RED;end else clock<=clock-1;
   default:state<=IA;
  endcase
 end
endmodule
