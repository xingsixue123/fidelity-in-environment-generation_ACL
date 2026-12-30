`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output reg [7:0] clock,
    output reg red,
    output reg yellow,
    output reg green
);
integer startup;
always @(posedge clk or negedge rst_n)if(!rst_n)begin startup<=0;clock<=10;red<=0;green<=0;yellow<=0;end
else if(startup<3)begin startup<=startup+1;if(startup==2)begin red<=1;clock<=10;end else clock<=clock-1'b1;end
else if(green && pass_request && clock>10)clock<=10;
else if(clock>1)clock<=clock-1'b1;
else if(red)begin red<=0;green<=1;clock<=60;end
else if(green)begin green<=0;yellow<=1;clock<=5;end
else begin yellow<=0;red<=1;clock<=10;end
endmodule
