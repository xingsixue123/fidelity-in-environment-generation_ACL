// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst_n,
    input pass_request,
    output reg [7:0] clock,
    output reg red,
    output reg yellow,
    output reg green
);
integer startup;integer color;
 always @(posedge clk or negedge rst_n)if(!rst_n)begin startup<=0;color<=0;clock<=10;red<=0;yellow<=0;green<=0;end
 else if(startup<3)begin startup<=startup+1;if(startup==2)begin red<=1;clock<=10;end else clock<=clock-1'b1;end
 else if(clock==1)begin
 case(color)0:begin color<=1;clock<=60;red<=0;green<=1;end
 1:begin color<=2;clock<=5;green<=0;yellow<=1;end
 2:begin color<=0;clock<=10;yellow<=0;red<=1;end endcase end
 else if(color==1&&pass_request&&clock>10)clock<=10;else clock<=clock-1'b1;
endmodule
