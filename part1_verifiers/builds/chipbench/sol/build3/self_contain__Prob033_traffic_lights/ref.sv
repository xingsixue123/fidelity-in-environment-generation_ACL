module RefModule(clk,rst_n,pass_request,clock,red,yellow,green);
input wire clk;
input wire rst_n;
input wire pass_request;
output reg [7:0] clock;
output reg red;
output reg yellow;
output reg green;
reg [1:0] phase;reg [2:0] flags;reg [1:0] startup;always @(posedge clk or negedge rst_n)if(!rst_n)begin clock<=10;phase<=0;startup<=0;flags<=0;red<=0;yellow<=0;green<=0;end else begin {red,yellow,green}<=flags;if(phase==0)begin if(startup==0)begin startup<=1;clock<=9;end else if(startup==1)begin startup<=2;clock<=8;flags<=3'b100;end else begin phase<=1;clock<=10;flags<=3'b100;end end else begin case(phase)1:flags<=3'b100;2:flags<=3'b001;3:flags<=3'b010;endcase if(clock==3)case(phase)1:begin phase<=2;clock<=60;end 2:begin phase<=3;clock<=5;end 3:begin phase<=1;clock<=10;end endcase else if(phase==2&&pass_request&&clock>10)clock<=10;else clock<=clock-1'b1;end end
endmodule
